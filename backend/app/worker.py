import logging
import os
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from pymongo import ASCENDING, ReturnDocument
from pymongo.mongo_client import MongoClient

from .config import get_settings
from .download import download_pdf
from .ingestion import chunk_pages, extract_pages
from .summary import summarize_paper

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("paperrag.worker")
MAX_ATTEMPTS = 4  # first try plus the three requested retries
LEASE_MINUTES = 45
VECTOR_INDEX_NAME = "chunks_vector_v1"
MAX_PDF_BYTES = 30 * 1024 * 1024
MAX_PDF_PAGES = 100
CHUNK_TOKENS = 384
CHUNK_OVERLAP_TOKENS = 60


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class IngestionWorker:
    def __init__(self, db):
        self.db = db
        self.settings = get_settings()
        self.model = None
        self.last_arxiv_download = 0.0

    def load_model(self):
        if self.model is None:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading embedding model %s on CPU", "BAAI/bge-small-en-v1.5")
            self.model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")
        return self.model

    def claim_one(self):
        now = now_utc()
        return self.db.jobs.find_one_and_update(
            {"type": "ingest_paper", "status": "queued", "attempts": {"$lt": MAX_ATTEMPTS},
             "available_at": {"$lte": now}},
            {"$set": {"status": "processing", "locked_at": now, "updated_at": now}, "$inc": {"attempts": 1}},
            sort=[("created_at", ASCENDING)],
            return_document=ReturnDocument.AFTER,
        )

    def recover_stuck_jobs(self):
        cutoff = now_utc() - timedelta(minutes=LEASE_MINUTES)
        stale = list(self.db.jobs.find({"status": "processing", "locked_at": {"$lt": cutoff}}).limit(100))
        for job in stale:
            if job.get("attempts", 0) < MAX_ATTEMPTS:
                self.db.jobs.update_one({"_id": job["_id"], "status": "processing"}, {"$set": {
                    "status": "queued", "available_at": now_utc(), "last_error": "Recovered a stuck worker lease",
                    "updated_at": now_utc(),
                }, "$unset": {"locked_at": ""}})
            else:
                self.db.jobs.update_one({"_id": job["_id"], "status": "processing"}, {"$set": {
                    "status": "failed", "last_error": "Worker lease expired after the retry limit", "updated_at": now_utc(),
                }, "$unset": {"locked_at": ""}})
                self.db.papers.update_one({"_id": job["paper_id"], "user_id": job["user_id"]}, {"$set": {
                    "status": "failed", "status_message": "Ingestion stopped after repeated worker interruptions.",
                }})
                self.db.chunks.delete_many({"paper_id": job["paper_id"], "user_id": job["user_id"]})
                self._remove_uploaded_file(job)

    def _remove_uploaded_file(self, job):
        path = job.get("uploaded_pdf_path")
        if path:
            try:
                Path(path).unlink(missing_ok=True)
            except OSError:
                logger.exception("Could not remove a temporary uploaded PDF")

    def _prepare_pages(self, paper: dict, job: dict) -> tuple[list[dict], str, bool]:
        upload_path = job.get("uploaded_pdf_path")
        if upload_path:
            path = Path(upload_path)
            if not path.is_file() or path.stat().st_size > MAX_PDF_BYTES:
                raise ValueError("Uploaded PDF is missing or exceeds the 30 MB limit")
            if path.read_bytes()[:5] != b"%PDF-":
                raise ValueError("The uploaded file is not a valid PDF")
            return extract_pages(path, MAX_PDF_PAGES), "pdf", False

        pdf_url = paper.get("pdf_url")
        if pdf_url:
            handle, raw_path = tempfile.mkstemp(prefix="paperrag-", suffix=".pdf")
            os.close(handle)
            path = Path(raw_path)
            try:
                try:
                    try:
                        self.last_arxiv_download = download_pdf(
                            pdf_url, path, MAX_PDF_BYTES, self.last_arxiv_download,
                        )
                    finally:
                        host = (urlsplit(pdf_url).hostname or "").lower()
                        if host == "arxiv.org" or host.endswith(".arxiv.org"):
                            self.last_arxiv_download = time.monotonic()
                except Exception as exc:
                    if not paper.get("abstract"):
                        raise ValueError(f"No open PDF could be downloaded and no abstract is available: {exc}") from exc
                    logger.info("Using abstract because the OA PDF was unavailable: %s", str(exc)[:200])
                    return [{"page": None, "text": paper["abstract"], "source": "abstract"}], "abstract", True
                if path.read_bytes()[:5] != b"%PDF-":
                    if paper.get("abstract"):
                        return [{"page": None, "text": paper["abstract"], "source": "abstract"}], "abstract", True
                    raise ValueError("The OpenAlex PDF link did not return a PDF and no abstract is available")
                return extract_pages(path, MAX_PDF_PAGES), "pdf", False
            finally:
                path.unlink(missing_ok=True)

        if paper.get("abstract"):
            return [{"page": None, "text": paper["abstract"], "source": "abstract"}], "abstract", True
        raise ValueError("No open PDF or abstract is available for this paper")

    def _wait_for_searchable_chunks(self, paper_id, user_id, first_chunk: dict):
        deadline = time.monotonic() + 15 * 60
        collection = self.db.chunks
        while time.monotonic() < deadline:
            indexes = list(collection.list_search_indexes(name=VECTOR_INDEX_NAME))
            if indexes and indexes[0].get("queryable"):
                matches = list(collection.aggregate([{
                    "$vectorSearch": {
                        "index": VECTOR_INDEX_NAME,
                        "path": "embedding",
                        "queryVector": first_chunk["embedding"],
                        "exact": True,
                        "limit": 1,
                        "filter": {"paper_id": paper_id, "user_id": user_id},
                    },
                }]))
                if matches:
                    return
            time.sleep(5)
        raise TimeoutError("Chunks did not become searchable in MongoDB Atlas within 15 minutes")

    def process(self, job: dict):
        paper_id, user_id = job["paper_id"], job["user_id"]
        paper = self.db.papers.find_one({"_id": paper_id, "user_id": user_id})
        if not paper:
            raise ValueError("Paper record was not found for this user")
        self.db.papers.update_one({"_id": paper_id, "user_id": user_id}, {"$set": {
            "status": "processing", "status_message": "Extracting paper text.",
        }})
        self.db.chunks.delete_many({"paper_id": paper_id, "user_id": user_id})
        pages, content_source, abstract_only = self._prepare_pages(paper, job)
        model = self.load_model()
        chunks = chunk_pages(pages, model.tokenizer, CHUNK_TOKENS, CHUNK_OVERLAP_TOKENS)
        if not chunks:
            raise ValueError("No usable text chunks could be created from this paper")
        self.db.papers.update_one({"_id": paper_id, "user_id": user_id}, {"$set": {
            "status": "processing", "status_message": f"Embedding {len(chunks)} text chunks.",
        }})
        vectors = model.encode([chunk["text"] for chunk in chunks], normalize_embeddings=True,
                               convert_to_numpy=True, show_progress_bar=False)
        if vectors.shape[1] != 384:
            raise ValueError(f"Embedding model returned {vectors.shape[1]} dimensions; expected 384")
        now = now_utc()
        documents = []
        for index, (chunk, vector) in enumerate(zip(chunks, vectors)):
            documents.append({
                "paper_id": paper_id, "user_id": user_id, "chunk_index": index,
                "text": chunk["text"], "page": chunk["page"], "source": chunk["source"],
                "embedding": vector.astype("float32", copy=False).tolist(), "created_at": now,
            })
        inserted = self.db.chunks.insert_many(documents, ordered=True)
        first_chunk = {**documents[0], "_id": inserted.inserted_ids[0]}
        self.db.papers.update_one({"_id": paper_id, "user_id": user_id}, {"$set": {
            "status": "processing", "status_message": "Waiting for Atlas to make the chunks searchable.",
        }})
        self._wait_for_searchable_chunks(paper_id, user_id, first_chunk)
        self.db.papers.update_one({"_id": paper_id, "user_id": user_id}, {"$set": {
            "status": "processing", "status_message": "Writing the paper summary.",
        }})
        try:
            summary = summarize_paper(paper.get("title", "Untitled paper"), pages, abstract_only)
            summary_status = "ready"
            status_message = "Indexed from the OpenAlex abstract only; no open PDF was available." if abstract_only else "Paper is ready."
        except Exception as exc:
            summary = None
            summary_status = "unavailable"
            status_message = (
                "Paper text is indexed and searchable, but Gemini could not create a summary. "
                "Check the worker log and Gemini API project access."
            )
            logger.warning("Paper %s was indexed but summary generation failed: %s", paper_id, str(exc)[:300])
        self.db.papers.update_one({"_id": paper_id, "user_id": user_id}, {"$set": {
            "status": "ready", "status_message": status_message, "summary": summary,
            "summary_status": summary_status,
            "content_source": content_source, "chunk_count": len(documents), "updated_at": now_utc(),
        }})
        self._remove_uploaded_file(job)
        self.db.jobs.update_one({"_id": job["_id"]}, {"$set": {"status": "complete", "completed_at": now_utc()}, "$unset": {"locked_at": ""}})

    def fail(self, job: dict, error: Exception):
        message = str(error).strip()[:500] or "Ingestion failed"
        attempts = job.get("attempts", 1)
        retry = attempts < MAX_ATTEMPTS
        if retry:
            delay_seconds = min(2 ** attempts, 60)
            self.db.jobs.update_one({"_id": job["_id"]}, {"$set": {
                "status": "queued", "available_at": now_utc() + timedelta(seconds=delay_seconds),
                "last_error": message, "updated_at": now_utc(),
            }, "$unset": {"locked_at": ""}})
            self.db.papers.update_one({"_id": job["paper_id"], "user_id": job["user_id"]}, {"$set": {
                "status": "queued", "status_message": f"Ingestion attempt failed; retry {attempts} of 3 is scheduled.",
            }})
            logger.warning("Job %s failed on attempt %s; retry scheduled: %s", job["_id"], attempts, message)
        else:
            self.db.jobs.update_one({"_id": job["_id"]}, {"$set": {
                "status": "failed", "last_error": message, "updated_at": now_utc(),
            }, "$unset": {"locked_at": ""}})
            self.db.papers.update_one({"_id": job["paper_id"], "user_id": job["user_id"]}, {"$set": {
                "status": "failed", "status_message": message,
            }})
            self.db.chunks.delete_many({"paper_id": job["paper_id"], "user_id": job["user_id"]})
            self._remove_uploaded_file(job)
            logger.error("Job %s failed permanently: %s", job["_id"], message)

    def run_forever(self):
        logger.info("PaperRAG ingestion worker started")
        while True:
            self.recover_stuck_jobs()
            job = self.claim_one()
            if not job:
                time.sleep(2)
                continue
            try:
                self.process(job)
            except Exception as exc:
                self.fail(job, exc)


def main():
    from .database import create_client, initialize_indexes

    client: MongoClient = create_client()
    client.admin.command("ping")
    db = client[get_settings().mongodb_database]
    initialize_indexes(db)
    try:
        IngestionWorker(db).run_forever()
    finally:
        client.close()


if __name__ == "__main__":
    main()
