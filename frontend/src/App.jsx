import { useEffect, useRef, useState } from 'react'

const API = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')
const CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, { credentials: 'include', ...options })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`)
  return data
}

function NavIcon({ name }) {
  const cls = 'size-4 shrink-0'
  if (name === 'papers') {
    return <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M7 3h7l5 5v13a1 1 0 0 1-1 1H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" /><path strokeLinecap="round" strokeLinejoin="round" d="M14 3v5h5M9 13h6M9 17h4" /></svg>
  }
  if (name === 'chat') {
    return <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H9l-5 4V6Z" /></svg>
  }
  if (name === 'saved') {
    return <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M5 4h14v17l-7-4-7 4V4Z" /></svg>
  }
  if (name === 'compare') {
    return <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M4 19V9M10 19V5M16 19v-7M22 19v-4" /></svg>
  }
  if (name === 'search') {
    return <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9"><circle cx="11" cy="11" r="7" /><path strokeLinecap="round" d="m20 20-3.5-3.5" /></svg>
  }
  if (name === 'upload') {
    return <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path strokeLinecap="round" strokeLinejoin="round" d="M12 16V4m0 0-4 4m4-4 4 4M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" /></svg>
  }
  return null
}

function ComparisonScreen({ library, paperIds, setPaperIds, question, setQuestion, result, busy, error, onCompare }) {
  const readyPapers = library.filter(paper => paper.status === 'ready')
  function togglePaper(id) {
    if (paperIds.includes(id)) setPaperIds(current => current.filter(item => item !== id))
    else if (paperIds.length < 3) setPaperIds(current => [...current, id])
  }
  const methods = [
    ['keyword', 'Keyword', 'bg-slate-400'],
    ['vector', 'Vector', 'bg-sky-400'],
    ['hybrid', 'Hybrid', 'bg-indigo-400'],
    ['hybrid_rerank', 'Hybrid + rerank', 'bg-emerald-400'],
  ]
  return <section className="mx-auto max-w-6xl px-6 pb-24 pt-10">
    <div className="flex flex-wrap items-center justify-between gap-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[.2em] text-indigo-400">Retrieval lab</p>
        <h1 className="mt-3 text-4xl font-semibold tracking-[-.04em] text-slate-50 md:text-5xl">Compare retrieval methods.</h1>
        <p className="mt-3 max-w-2xl text-slate-400">One question, the same selected papers, four retrieval results. This screen makes no Gemini call.</p>
      </div>
      <div className="hidden overflow-hidden rounded-2xl border border-slate-800/90 bg-slate-900/70 p-2 shadow-lg shadow-black/30 sm:block">
        <img src="/images/compare-lab.svg" alt="Four retrieval methods comparison visual" className="h-24 w-auto rounded-xl object-cover" />
      </div>
    </div>

    <div className="mt-8 rounded-3xl border border-slate-800/90 bg-slate-900/75 p-5 shadow-xl shadow-black/30 backdrop-blur-md md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-slate-100">Select 1–3 ready papers</h2>
        <span className="rounded-full border border-slate-700/80 bg-slate-950/70 px-3 py-1 text-xs font-medium text-slate-300">{paperIds.length} / 3 selected</span>
      </div>
      {readyPapers.length === 0 ? <p className="mt-4 text-sm text-slate-400">There are no ready papers yet. Add a paper and wait for ingestion to finish.</p> : <div className="mt-4 flex flex-wrap gap-2">{readyPapers.map(paper => {
        const chosen = paperIds.includes(paper.id)
        return <button key={paper.id} type="button" onClick={() => togglePaper(paper.id)} className={`max-w-full truncate rounded-full px-4 py-2 text-sm font-medium transition ${chosen ? 'border border-indigo-400/50 bg-indigo-500 text-white shadow-md shadow-indigo-500/20' : 'border border-slate-700 bg-slate-950/60 text-slate-300 hover:border-slate-600 hover:bg-slate-800/80'} ${!chosen && paperIds.length >= 3 ? 'cursor-not-allowed opacity-40' : ''}`}>{chosen ? '✓ ' : '+ '}{paper.title}</button>
      })}</div>}
      <form onSubmit={onCompare} className="mt-6 flex flex-col gap-3 border-t border-slate-800/80 pt-5 sm:flex-row">
        <label className="sr-only" htmlFor="comparison-question">Question to compare</label>
        <input id="comparison-question" value={question} onChange={event => setQuestion(event.target.value)} maxLength={2000} placeholder="Ask one question about the selected papers…" className="min-w-0 flex-1 rounded-2xl border border-slate-700/80 bg-slate-950/80 px-4 py-3 text-slate-100 placeholder:text-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/30" />
        <button disabled={busy || paperIds.length === 0 || !question.trim()} className="rounded-2xl bg-indigo-500 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-400 disabled:cursor-not-allowed disabled:opacity-45">{busy ? 'Comparing…' : 'Compare retrieval'}</button>
      </form>
      {error && <p role="alert" className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300">{error}</p>}
    </div>

    {result && <div className="mt-8">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div><p className="text-xs font-medium uppercase tracking-widest text-slate-500">Question</p><p className="mt-1 font-medium text-slate-100">{result.question}</p></div>
        <span className="rounded-full border border-slate-800 bg-slate-900/80 px-3 py-1 text-xs text-slate-400">All {result.paper_count} selected papers included · No Gemini call</span>
      </div>
      <div className="overflow-x-auto pb-3"><div className="grid min-w-[1160px] grid-cols-4 gap-4">{methods.map(([key, title, barColor]) => {
        const method = result.methods[key]
        return <section key={key} className="overflow-hidden rounded-3xl border border-slate-800/90 bg-slate-900/75 p-4 shadow-lg shadow-black/25">
          <div className={`-mx-4 -mt-4 mb-4 h-1 ${barColor}`} />
          <div className="border-b border-slate-800/80 pb-3"><h2 className="font-semibold text-slate-100">{title}</h2><p className="mt-1 text-xs text-slate-400">{method.latency_ms} ms · {method.score_label}</p></div>
          {method.results.length === 0 ? <p className="py-6 text-sm text-slate-500">No matching chunks.</p> : <ol className="mt-3 space-y-3">{method.results.map(item => <li key={`${item.rank}-${item.paper_title}-${item.page}`} className="rounded-2xl border border-slate-800/80 bg-slate-950/75 p-3"><div className="flex items-center justify-between gap-2 text-xs"><span className="font-semibold text-indigo-300">Rank {item.rank}</span><span className="rounded-md bg-slate-900 px-1.5 py-0.5 font-mono text-slate-300">{Number(item.score).toFixed(4)}</span></div><p className="mt-2 line-clamp-2 text-xs font-semibold leading-5 text-slate-100">{item.paper_title}</p><p className="mt-2 line-clamp-6 text-xs leading-5 text-slate-300">{item.text}</p><p className="mt-3 border-t border-slate-800/80 pt-2 text-[11px] text-slate-500">{item.page ? `Page ${item.page}` : item.source === 'abstract' ? 'OpenAlex abstract' : 'Page unavailable'}</p></li>)}</ol>}
        </section>
      })}</div></div>
    </div>}
  </section>
}

function ChatScreen({ library, paperIds, setPaperIds, question, setQuestion, messages, busy, error,
  activeChatId, onSend, onNewChat, onSavedChats }) {
  const readyPapers = library.filter(paper => paper.status === 'ready')
  function togglePaper(id) {
    if (paperIds.includes(id)) setPaperIds(current => current.filter(item => item !== id))
    else if (paperIds.length < 3) setPaperIds(current => [...current, id])
  }
  return <section className="mx-auto max-w-5xl px-6 pb-24 pt-10">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[.2em] text-indigo-400">Paper chat</p>
        <h1 className="mt-3 text-4xl font-semibold tracking-[-.04em] text-slate-50 md:text-5xl">Ask the papers.</h1>
        <p className="mt-3 max-w-2xl text-slate-400">Answers use the best five chunks from selected papers. Follow-ups use recent messages, and relevant exchanges from your other chats may be included.</p>
      </div>
      <div className="flex gap-2">
        <button type="button" onClick={onSavedChats} className="rounded-full border border-slate-700 bg-slate-900/80 px-4 py-2 text-sm font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-800">Saved chats</button>
        <button type="button" onClick={onNewChat} className="rounded-full bg-indigo-500 px-4 py-2 text-sm font-medium text-white shadow-md shadow-indigo-500/20 transition hover:bg-indigo-400">New chat</button>
      </div>
    </div>

    <section className="mt-8 rounded-3xl border border-slate-800/90 bg-slate-900/75 p-5 shadow-xl shadow-black/30 backdrop-blur-md md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-semibold text-slate-100">Selected ready papers</h2>
        <span className="text-sm text-slate-400">{paperIds.length} / 3 selected · optional for earlier-chat questions</span>
      </div>
      {readyPapers.length === 0 ? <p className="mt-4 text-sm text-slate-400">No ready papers yet. You can still ask about a previous chat.</p> : <div className="mt-4 flex flex-wrap gap-2">{readyPapers.map(paper => {
        const chosen = paperIds.includes(paper.id)
        return <button key={paper.id} type="button" onClick={() => togglePaper(paper.id)} className={`max-w-full truncate rounded-full px-4 py-2 text-sm font-medium transition ${chosen ? 'border border-indigo-400/50 bg-indigo-500 text-white shadow-md shadow-indigo-500/20' : 'border border-slate-700 bg-slate-950/60 text-slate-300 hover:border-slate-600 hover:bg-slate-800/80'} ${!chosen && paperIds.length >= 3 ? 'cursor-not-allowed opacity-40' : ''}`}>{chosen ? '✓ ' : '+ '}{paper.title}</button>
      })}</div>}
    </section>

    <section className="mt-6 rounded-3xl border border-slate-800/90 bg-slate-900/75 p-5 shadow-xl shadow-black/30 backdrop-blur-md md:p-7">
      {!activeChatId && messages.length === 0 && <p className="mb-3 text-xs font-medium uppercase tracking-widest text-slate-500">New chat</p>}
      {messages.length === 0 ? <div className="flex flex-col items-center rounded-2xl border border-slate-800/80 bg-slate-950/65 px-5 py-8 text-center">
        <img src="/images/chat-memory.svg" alt="Cited paper chat illustration" className="mb-4 h-32 w-auto rounded-2xl border border-slate-800/80 shadow-lg shadow-black/30" />
        <p className="font-medium text-slate-100">Your conversation will appear here.</p>
        <p className="mt-2 text-sm text-slate-400">Select ready papers for a cited answer, or ask about a previous chat.</p>
      </div> : <div className="space-y-6">{messages.map(message => <article key={message.id} className={message.role === 'user' ? 'ml-auto max-w-2xl rounded-3xl bg-gradient-to-br from-indigo-600 to-indigo-500 px-5 py-4 text-white shadow-lg shadow-indigo-500/15' : 'max-w-3xl rounded-3xl border border-slate-800/80 bg-slate-950/65 px-5 py-4'}><p className="whitespace-pre-wrap text-sm leading-7 text-slate-100">{message.text || (message.role === 'assistant' && busy ? 'Searching and writing…' : '')}</p>{message.role === 'assistant' && message.memory_chats?.length > 0 && <div className="mt-4 border-t border-slate-800 pt-3"><p className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">Past chats used</p><ul className="space-y-1">{message.memory_chats.map(item => <li key={`${item.chat_id}-${item.date}`} className="text-xs text-slate-400">{item.title} · {item.date}</li>)}</ul></div>}{message.role === 'assistant' && message.citations?.length > 0 && <div className="mt-4 border-t border-slate-800 pt-3"><p className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">Retrieved citations</p><ul className="space-y-2">{message.citations.map(citation => <li key={citation.id} className="text-xs leading-5 text-slate-300"><span className="mr-2 rounded bg-indigo-500/15 px-1.5 py-0.5 font-semibold text-indigo-300">[{citation.id}]</span>{citation.file_name ? <>{citation.file_name}{citation.page ? ` · p. ${citation.page}` : ''}</> : <>{citation.source_link ? <a className="font-medium text-sky-300 underline decoration-sky-500/40 underline-offset-2 hover:text-sky-200" href={citation.source_link} target="_blank" rel="noreferrer">{citation.title}</a> : citation.title}{citation.page ? ` · p. ${citation.page}` : citation.source === 'abstract' ? ' · abstract' : ''}</>}</li>)}</ul></div>}</article>)}</div>}
      <form onSubmit={onSend} className="mt-6 flex flex-col gap-3 border-t border-slate-800/80 pt-5 sm:flex-row">
        <label className="sr-only" htmlFor="chat-question">Ask about papers or earlier chats</label>
        <input id="chat-question" value={question} onChange={event => setQuestion(event.target.value)} maxLength={4000} placeholder="Ask about selected papers or an earlier chat…" className="min-w-0 flex-1 rounded-2xl border border-slate-700/80 bg-slate-950/80 px-4 py-3 text-slate-100 placeholder:text-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/30" />
        <button disabled={busy || !question.trim()} className="rounded-2xl bg-indigo-500 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-400 disabled:cursor-not-allowed disabled:opacity-45">{busy ? 'Answering…' : 'Ask'}</button>
      </form>
      {error && <p role="alert" className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300">{error}</p>}
      <p className="mt-4 text-xs leading-5 text-slate-500">Your question, retrieved paper passages, and relevant past-chat messages are sent to Google Gemini. Past messages are context, not evidence for paper claims. On Google’s free tier, submitted content may be used to improve Google products.</p>
    </section>
  </section>
}

function SavedChatsScreen({ chats, error, onNewChat, onOpen, onDelete }) {
  return <section className="mx-auto max-w-5xl px-6 pb-24 pt-10">
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[.2em] text-indigo-400">Your history</p>
        <h1 className="mt-3 text-4xl font-semibold tracking-[-.04em] text-slate-50">Saved chats.</h1>
        <p className="mt-3 text-slate-400">Reopen a conversation to continue it, or remove it and its saved messages.</p>
      </div>
      <button type="button" onClick={onNewChat} className="rounded-full bg-indigo-500 px-4 py-2 text-sm font-medium text-white shadow-md shadow-indigo-500/20 transition hover:bg-indigo-400">New chat</button>
    </div>
    {error && <p role="alert" className="mt-5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300">{error}</p>}
    {chats.length === 0 ? <div className="mt-8 flex flex-col items-center rounded-3xl border border-dashed border-slate-800 bg-slate-900/50 px-6 py-10 text-center">
      <img src="/images/chat-memory.svg" alt="Saved chat history" className="mb-4 h-28 w-auto rounded-2xl border border-slate-800/80 opacity-85" />
      <p className="text-sm text-slate-400">No saved chats yet. Your first question will create one.</p>
    </div> : <ul className="mt-8 space-y-3">{chats.map(chat => <li key={chat.id} className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-800/90 bg-slate-900/75 p-4 transition hover:border-indigo-500/40"><button type="button" onClick={() => onOpen(chat.id)} className="min-w-0 flex-1 text-left"><span className="block truncate font-medium text-slate-100">{chat.title}</span><span className="mt-1 block text-xs text-slate-400">Updated {chat.updated_at ? new Date(chat.updated_at).toLocaleString() : 'recently'}</span></button><button type="button" onClick={() => onDelete(chat)} className="rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs font-medium text-rose-300 transition hover:bg-rose-500/20">Delete</button></li>)}</ul>}
  </section>
}

function App() {
  const buttonRef = useRef(null)
  const [csrf, setCsrf] = useState('')
  const [user, setUser] = useState(null)
  const [notice, setNotice] = useState('Checking your local PaperRAG setup…')
  const [query, setQuery] = useState('')
  const [papers, setPapers] = useState([])
  const [selected, setSelected] = useState([])
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(false)
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [searched, setSearched] = useState(false)
  const [library, setLibrary] = useState([])
  const [libraryError, setLibraryError] = useState('')
  const [ingesting, setIngesting] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [screen, setScreen] = useState('papers')
  const [comparisonPaperIds, setComparisonPaperIds] = useState([])
  const [comparisonQuestion, setComparisonQuestion] = useState('')
  const [comparisonResult, setComparisonResult] = useState(null)
  const [comparisonBusy, setComparisonBusy] = useState(false)
  const [comparisonError, setComparisonError] = useState('')
  const [chatPaperIds, setChatPaperIds] = useState([])
  const [chatQuestion, setChatQuestion] = useState('')
  const [chatMessages, setChatMessages] = useState([])
  const [chatBusy, setChatBusy] = useState(false)
  const [chatError, setChatError] = useState('')
  const [activeChatId, setActiveChatId] = useState(null)
  const [savedChats, setSavedChats] = useState([])
  const [savedChatsError, setSavedChatsError] = useState('')

  useEffect(() => {
    let cancelled = false
    request('/auth/csrf').then(({ csrf_token }) => {
      if (cancelled) return
      setCsrf(csrf_token)
      return request('/auth/me').then(setUser).catch(() => setUser(null))
    }).catch(error => { if (!cancelled) setNotice(error.message) })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    if (!user) return undefined
    let active = true
    const refresh = () => request('/papers/mine').then(data => {
      if (active) { setLibrary(data.papers); setLibraryError('') }
    }).catch(error => { if (active) setLibraryError(`Paper library could not refresh: ${error.message}`) })
    refresh()
    const interval = window.setInterval(refresh, 4000)
    return () => { active = false; window.clearInterval(interval) }
  }, [user])

  useEffect(() => {
    if (!user) {
      setSavedChats([])
      return undefined
    }
    let active = true
    request('/chat').then(data => {
      if (active) { setSavedChats(data.chats || []); setSavedChatsError('') }
    }).catch(error => { if (active) setSavedChatsError(error.message) })
    return () => { active = false }
  }, [user])

  useEffect(() => {
    if (!CLIENT_ID || user || !csrf || !buttonRef.current) return
    const render = () => {
      if (!window.google?.accounts?.id || !buttonRef.current) return
      window.google.accounts.id.initialize({
        client_id: CLIENT_ID,
        callback: async ({ credential }) => {
          try {
            const signedIn = await request('/auth/google', {
              method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
              body: JSON.stringify({ credential }),
            })
            setSelected([])
            setPapers([])
            setSearched(false)
            setComparisonPaperIds([])
            setComparisonResult(null)
            setChatPaperIds([])
            setChatMessages([])
            setActiveChatId(null)
            setUser(signedIn)
          } catch (error) { setNotice(error.message) }
        },
      })
      window.google.accounts.id.renderButton(buttonRef.current, { theme: 'filled_black', size: 'large', shape: 'pill', text: 'signin_with' })
    }
    if (window.google?.accounts?.id) render()
    else {
      const script = document.createElement('script')
      script.src = 'https://accounts.google.com/gsi/client'
      script.async = true
      script.onload = render
      script.onerror = () => setNotice('Google sign-in could not load. Check your connection.')
      document.head.appendChild(script)
    }
  }, [csrf, user])

  async function signOut() {
    try {
      await request('/auth/logout', { method: 'POST', headers: { 'X-CSRF-Token': csrf } })
      setUser(null)
      setSelected([])
      setPapers([])
      setSearched(false)
      setComparisonPaperIds([])
      setComparisonResult(null)
      setChatPaperIds([])
      setChatMessages([])
      setActiveChatId(null)
      setSavedChats([])
      setScreen('papers')
    } catch (error) { setNotice(error.message) }
  }

  async function searchPapers(nextPage = 1) {
    const term = query.trim()
    if (!term || searching) return
    setSearching(true)
    setSearchError('')
    try {
      const result = await request(`/papers/search?q=${encodeURIComponent(term)}&page=${nextPage}`)
      setPapers(current => nextPage === 1 ? result.results : [...current, ...result.results])
      setPage(result.page)
      setHasMore(result.has_more)
      setSearched(true)
    } catch (error) {
      setSearchError(error.message)
    } finally {
      setSearching(false)
    }
  }

  async function ingestSelected() {
    if (selected.length === 0 || ingesting) return
    setIngesting(true)
    setSearchError('')
    try {
      await request('/papers/ingest', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: JSON.stringify({ paper_ids: selected.map(paper => paper.id) }) })
      setSelected([])
      const data = await request('/papers/mine')
      setLibrary(data.papers)
    } catch (error) { setSearchError(error.message) }
    finally { setIngesting(false) }
  }

  async function uploadPaper(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setUploadError('')
    if (file.size > 30 * 1024 * 1024) { setUploadError('PDF files must be 30 MB or smaller.'); return }
    const body = new FormData()
    body.append('file', file)
    try {
      await request('/papers/upload', { method: 'POST', headers: { 'X-CSRF-Token': csrf }, body })
      const data = await request('/papers/mine')
      setLibrary(data.papers)
    } catch (error) { setUploadError(error.message) }
  }

  async function compareRetrieval(event) {
    event.preventDefault()
    if (comparisonBusy || comparisonPaperIds.length === 0 || !comparisonQuestion.trim()) return
    setComparisonBusy(true)
    setComparisonError('')
    try {
      const data = await request('/papers/compare', {
        method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({ question: comparisonQuestion, paper_ids: comparisonPaperIds }),
      })
      setComparisonResult(data)
    } catch (error) { setComparisonError(error.message) }
    finally { setComparisonBusy(false) }
  }

  async function refreshSavedChats() {
    try {
      const data = await request('/chat')
      setSavedChats(data.chats || [])
      setSavedChatsError('')
    } catch (error) { setSavedChatsError(error.message) }
  }

  function startNewChat() {
    setActiveChatId(null)
    setChatMessages([])
    setChatQuestion('')
    setChatPaperIds([])
    setChatError('')
    setScreen('chat')
  }

  async function openSavedChat(chatId) {
    setChatError('')
    setSavedChatsError('')
    try {
      const data = await request(`/chat/${encodeURIComponent(chatId)}`)
      setActiveChatId(data.id)
      setChatMessages(data.messages || [])
      setChatPaperIds(data.paper_ids || [])
      setChatQuestion('')
      setScreen('chat')
    } catch (error) { setSavedChatsError(error.message) }
  }

  async function deleteSavedChat(chat) {
    if (!window.confirm(`Delete “${chat.title}” and all its saved messages? This cannot be undone.`)) return
    setSavedChatsError('')
    try {
      await request(`/chat/${encodeURIComponent(chat.id)}`, {
        method: 'DELETE', headers: { 'X-CSRF-Token': csrf },
      })
      setSavedChats(current => current.filter(item => item.id !== chat.id))
      if (activeChatId === chat.id) startNewChat()
    } catch (error) { setSavedChatsError(error.message) }
  }

  async function sendChat(event) {
    event.preventDefault()
    const question = chatQuestion.trim()
    if (chatBusy || !question) return
    const userId = `user-${Date.now()}`
    const assistantId = `assistant-${Date.now()}-${Math.random().toString(36).slice(2)}`
    setChatMessages(current => [...current, { id: userId, role: 'user', text: question }, { id: assistantId, role: 'assistant', text: '', citations: [], memory_chats: [] }])
    setChatQuestion('')
    setChatBusy(true)
    setChatError('')
    const appendAnswer = text => setChatMessages(current => current.map(message => message.id === assistantId ? { ...message, text: message.text + text } : message))
    const setCitations = citations => setChatMessages(current => current.map(message => message.id === assistantId ? { ...message, citations } : message))
    try {
      const response = await fetch(`${API}/chat/stream`, {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({ question, paper_ids: chatPaperIds, chat_id: activeChatId }),
      })
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}))
        throw new Error(payload.detail || `Request failed (${response.status})`)
      }
      if (!response.body) throw new Error('The answer stream could not be opened.')
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let finished = false
      const consume = frame => {
        const line = frame.split('\n').find(item => item.startsWith('data:'))
        if (!line) return
        const event = JSON.parse(line.slice(5).trim())
        if (event.type === 'chat') setActiveChatId(event.chat_id)
        if (event.type === 'memory') {
          const matches = event.chats || []
          setChatMessages(current => current.map(message => message.id === assistantId ? { ...message, memory_chats: matches } : message))
        }
        if (event.type === 'sources') setCitations(event.citations || [])
        if (event.type === 'delta') appendAnswer(event.text || '')
        if (event.type === 'error') { setChatError(event.message); appendAnswer(event.message) }
        if (event.type === 'done') { finished = true; refreshSavedChats() }
      }
      while (!finished) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const frames = buffer.split('\n\n')
        buffer = frames.pop() || ''
        for (const frame of frames) consume(frame)
      }
      buffer += decoder.decode()
      if (buffer.trim()) consume(buffer)
      if (!finished) {
        const message = 'The answer stream ended before completion. Check your connection and try again.'
        setChatError(message)
        appendAnswer(message)
      }
    } catch (error) {
      setChatError(error.message)
      appendAnswer(error.message)
    } finally { setChatBusy(false) }
  }

  function togglePaper(paper) {
    if (selected.some(item => item.id === paper.id)) {
      setSelected(current => current.filter(item => item.id !== paper.id))
    } else if (selected.length >= 3) {
      setSearchError('You can select up to 3 papers.')
    } else {
      setSearchError('')
      setSelected(current => [...current, paper])
    }
  }

  const navBtnClass = active => `inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition ${active ? 'border-indigo-400/50 bg-indigo-500/15 text-indigo-200 shadow-sm shadow-indigo-500/10' : 'border-slate-700/80 bg-slate-900/60 text-slate-300 hover:border-slate-600 hover:bg-slate-800/80 hover:text-white'}`

  return <main className="relative min-h-screen overflow-x-hidden bg-[#070b14] text-slate-100">
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 overflow-hidden">
      <div className="absolute -top-40 left-1/2 h-[34rem] w-[56rem] -translate-x-1/2 rounded-full bg-indigo-600/15 blur-3xl" />
      <div className="absolute bottom-0 right-0 h-[24rem] w-[32rem] rounded-full bg-sky-500/10 blur-3xl" />
    </div>

    <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#070b14]/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-4">
        <a className="flex items-center gap-3 font-semibold tracking-tight text-slate-50" href="/">
          <span className="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-indigo-500 to-sky-500 text-white shadow-lg shadow-indigo-500/25">P</span>
          <span>PaperRAG</span>
        </a>
        {user && <div className="flex flex-wrap items-center justify-end gap-2">
          <button className={navBtnClass(screen === 'papers')} onClick={() => setScreen('papers')}><NavIcon name="papers" />My papers</button>
          <button className={navBtnClass(screen === 'chat')} onClick={() => setScreen('chat')}><NavIcon name="chat" />Chat</button>
          <button className={navBtnClass(screen === 'saved')} onClick={() => setScreen('saved')}><NavIcon name="saved" />Saved chats</button>
          <button className={navBtnClass(screen === 'compare')} onClick={() => setScreen('compare')}><NavIcon name="compare" />Compare</button>
          <button className="rounded-full border border-slate-700/80 bg-slate-900/60 px-4 py-2 text-sm text-slate-300 transition hover:border-slate-600 hover:bg-slate-800 hover:text-white" onClick={signOut}>Sign out</button>
        </div>}
      </div>
    </header>

    <div className="relative z-10">
      {user ? (screen === 'compare' ? <ComparisonScreen library={library} paperIds={comparisonPaperIds} setPaperIds={ids => { setComparisonPaperIds(ids); setComparisonResult(null) }} question={comparisonQuestion} setQuestion={value => { setComparisonQuestion(value); setComparisonResult(null) }} result={comparisonResult} busy={comparisonBusy} error={comparisonError} onCompare={compareRetrieval} /> : screen === 'chat' ? <ChatScreen library={library} paperIds={chatPaperIds} setPaperIds={ids => setChatPaperIds(ids)} question={chatQuestion} setQuestion={setChatQuestion} messages={chatMessages} busy={chatBusy} error={chatError} activeChatId={activeChatId} onSend={sendChat} onNewChat={startNewChat} onSavedChats={() => setScreen('saved')} /> : screen === 'saved' ? <SavedChatsScreen chats={savedChats} error={savedChatsError} onNewChat={startNewChat} onOpen={openSavedChat} onDelete={deleteSavedChat} /> : <section className="mx-auto max-w-6xl px-6 pb-24 pt-10">
        <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="mb-3 text-xs font-semibold uppercase tracking-[.2em] text-indigo-400">Your research desk</p>
            <h1 className="text-4xl font-semibold tracking-[-.04em] text-slate-50 md:text-5xl">Find your papers.</h1>
            <p className="mt-3 text-slate-400">Search across research fields, then choose up to three papers to work with.</p>
          </div>
          <div className="flex items-center gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-slate-700 bg-slate-900/90 px-4 py-2 text-sm font-medium text-slate-200 transition hover:border-indigo-400/50 hover:bg-slate-800"><NavIcon name="upload" />Upload PDF<input type="file" accept="application/pdf,.pdf" onChange={uploadPaper} className="hidden" /></label>
            <span className="rounded-full border border-slate-800 bg-slate-900/80 px-4 py-2 text-sm text-slate-300 shadow-sm">{selected.length} / 3 selected</span>
          </div>
        </div>
        {uploadError && <p role="alert" className="mb-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300">{uploadError}</p>}
        <form className="flex flex-col gap-3 sm:flex-row" onSubmit={event => { event.preventDefault(); setPapers([]); searchPapers(1) }}>
          <label className="sr-only" htmlFor="paper-search">Search research papers</label>
          <div className="relative flex flex-1 items-center">
            <span className="pointer-events-none absolute left-4 text-slate-500"><NavIcon name="search" /></span>
            <input id="paper-search" value={query} onChange={event => setQuery(event.target.value)} maxLength={200} placeholder="Search titles, abstracts, or full text…" className="min-w-0 w-full rounded-2xl border border-slate-700/80 bg-slate-900/80 py-4 pl-11 pr-5 text-base text-slate-100 placeholder:text-slate-500 outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/30" />
          </div>
          <button disabled={searching || !query.trim()} className="rounded-2xl bg-indigo-500 px-7 py-4 font-medium text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-400 disabled:cursor-wait disabled:opacity-50">{searching ? 'Searching…' : 'Search papers'}</button>
        </form>
        {searchError && <p role="alert" className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300">{searchError}</p>}
        <div className="mt-8 grid gap-7 lg:grid-cols-[minmax(0,1fr)_310px]">
          <div className="space-y-4">
            {papers.length === 0 && !searching && <div className="flex flex-col items-center rounded-3xl border border-dashed border-slate-800 bg-slate-900/45 px-6 py-10 text-center">
              <img src="/images/empty-desk.svg" alt="Research desk illustration" className="mb-4 h-32 w-auto rounded-2xl border border-slate-800/80 shadow-lg shadow-black/30" />
              <p className="text-sm text-slate-400">{searched ? 'No matching papers found. Try another search.' : 'Search a topic, question, or paper title to begin.'}</p>
            </div>}
            {papers.map(paper => {
              const isSelected = selected.some(item => item.id === paper.id)
              return <article key={paper.id} className="rounded-3xl border border-slate-800/90 bg-slate-900/75 p-5 shadow-lg shadow-black/25 transition hover:border-indigo-500/35 md:p-6">
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <p className="text-xs font-medium uppercase tracking-widest text-slate-500">{paper.year || 'Year not listed'} · {paper.license}</p>
                    <h2 className="mt-2 text-lg font-semibold leading-7 text-slate-50">{paper.title}</h2>
                  </div>
                  <button type="button" onClick={() => togglePaper(paper)} className={`shrink-0 rounded-full px-4 py-2 text-sm font-medium transition ${isSelected ? 'border border-indigo-400/50 bg-indigo-500/20 text-indigo-200' : 'border border-slate-700 bg-slate-950/60 text-slate-300 hover:border-slate-600 hover:bg-slate-800'}`}>{isSelected ? '✓ Selected' : 'Select'}</button>
                </div>
                <p className="mt-2 text-sm text-slate-400">{paper.authors.length ? paper.authors.slice(0, 6).join(', ') + (paper.authors.length > 6 ? `, and ${paper.authors.length - 6} more` : '') : 'Authors not listed'}</p>
                <p className="mt-4 line-clamp-4 text-sm leading-6 text-slate-300">{paper.abstract || 'No abstract is available in OpenAlex for this work.'}</p>
                {paper.source_link && <a href={paper.source_link} target="_blank" rel="noreferrer" className="mt-4 inline-flex text-sm font-medium text-sky-300 underline decoration-sky-500/30 underline-offset-4 hover:text-sky-200 hover:decoration-sky-300">Open source record ↗</a>}
              </article>
            })}
            {hasMore && <button disabled={searching} onClick={() => searchPapers(page + 1)} className="w-full rounded-2xl border border-slate-700 bg-slate-900/80 px-5 py-3 text-sm font-medium text-slate-200 transition hover:bg-slate-800 disabled:opacity-50">{searching ? 'Loading…' : 'Load more results'}</button>}
          </div>
          <aside className="h-fit rounded-3xl border border-slate-800/90 bg-slate-900/80 p-5 shadow-xl shadow-black/30 backdrop-blur-md lg:sticky lg:top-24">
            <p className="text-xs font-medium uppercase tracking-widest text-slate-500">Selected papers</p>
            <h2 className="mt-2 text-lg font-semibold text-slate-100">Your working set</h2>
            {selected.length === 0 ? <p className="mt-4 text-sm leading-6 text-slate-400">Choose up to three papers from your search results. Your selections stay here while you search.</p> : <ol className="mt-4 space-y-3">{selected.map((paper, index) => <li key={paper.id} className="flex gap-3 rounded-2xl border border-slate-800/80 bg-slate-950/75 p-3"><span className="pt-0.5 text-xs font-semibold text-indigo-400">0{index + 1}</span><div className="min-w-0 flex-1"><p className="line-clamp-2 text-sm font-medium leading-5 text-slate-100">{paper.title}</p><button onClick={() => togglePaper(paper)} className="mt-2 text-xs text-slate-400 underline underline-offset-2 hover:text-rose-300">Remove</button></div></li>)}</ol>}
            {selected.length > 0 && <button onClick={ingestSelected} disabled={ingesting} className="mt-5 w-full rounded-xl bg-indigo-500 px-4 py-3 text-sm font-medium text-white shadow-lg shadow-indigo-500/20 transition hover:bg-indigo-400 disabled:opacity-50">{ingesting ? 'Adding papers…' : 'Add selected papers'}</button>}
            <p className="mt-5 border-t border-slate-800 pt-4 text-xs leading-5 text-slate-500">OpenAlex provides the search metadata. A paper may not have a reported abstract or license.</p>
          </aside>
        </div>
        <section className="mt-14">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div><p className="text-xs font-medium uppercase tracking-widest text-slate-500">Private to your account</p><h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-50">My papers</h2></div>
            <p className="max-w-xl text-xs leading-5 text-slate-400">Paper text and abstracts are sent to Google Gemini to create summaries. On Google’s free tier, submitted content may be used to improve Google products. Temporary PDF files are removed after indexing.</p>
          </div>
          {libraryError && <p role="alert" className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-300">{libraryError}</p>}
          {library.length === 0 ? <p className="mt-5 rounded-2xl border border-dashed border-slate-800 bg-slate-900/40 px-5 py-7 text-sm text-slate-400">Your ingested papers and uploads will appear here.</p> : <div className="mt-5 grid gap-4 md:grid-cols-2">{library.map(paper => <article key={paper.id} className="rounded-3xl border border-slate-800/90 bg-slate-900/75 p-5 shadow-lg shadow-black/25"><div className="flex items-start justify-between gap-4"><div className="min-w-0"><p className="text-xs font-medium uppercase tracking-widest text-slate-500">{paper.kind === 'upload' ? 'Private upload' : `${paper.year || 'Year not listed'} · ${paper.license}`}</p><h3 className="mt-2 font-semibold leading-6 text-slate-100">{paper.title}</h3></div><span className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${paper.status === 'ready' ? 'border border-emerald-500/30 bg-emerald-500/15 text-emerald-300' : paper.status === 'failed' ? 'border border-rose-500/30 bg-rose-500/15 text-rose-300' : 'border border-amber-500/30 bg-amber-500/15 text-amber-300'}`}>{paper.status}</span></div><p className="mt-3 text-sm text-slate-400">{paper.status_message}</p>{paper.summary && <p className="mt-4 border-t border-slate-800 pt-4 text-sm leading-6 text-slate-300">{paper.summary}</p>}{paper.source_link && <a href={paper.source_link} target="_blank" rel="noreferrer" className="mt-3 inline-flex text-xs font-medium text-sky-300 underline underline-offset-4 hover:text-sky-200">Open source record ↗</a>}</article>)}</div>}
        </section>
      </section>) : <section className="mx-auto grid max-w-6xl gap-12 px-6 pb-24 pt-14 md:grid-cols-[1.05fr_.95fr] md:items-center md:pt-20">
        <div>
          <p className="mb-5 text-xs font-semibold uppercase tracking-[.2em] text-indigo-400">Research, with receipts</p>
          <h1 className="max-w-2xl text-5xl font-semibold leading-[1.05] tracking-[-.045em] text-slate-50 md:text-7xl">A clearer way through the literature.</h1>
          <p className="mt-7 max-w-xl text-lg leading-8 text-slate-400">Search papers, bring your own PDFs, and ask questions grounded in the sources you select.</p>
          <div className="mt-9 flex flex-wrap items-center gap-3">
            {!user && <div ref={buttonRef} />}
            {user && <div className="flex items-center gap-3 rounded-full border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-slate-200"><span className="size-2 rounded-full bg-emerald-400" /> Signed in as {user.email}</div>}
            {!CLIENT_ID && <span className="text-sm text-amber-300">Set VITE_GOOGLE_CLIENT_ID in .env to enable sign-in.</span>}
          </div>
          {notice && !user && <p className="mt-4 text-sm text-slate-400">{notice}</p>}
        </div>
        <div className="relative rounded-[2rem] border border-slate-800/90 bg-slate-900/80 p-5 shadow-[0_24px_80px_-32px_rgba(0,0,0,.75)] backdrop-blur-md md:p-7">
          <div className="mb-5 overflow-hidden rounded-2xl border border-slate-800/90 bg-slate-950">
            <img src="/images/hero-research.svg" alt="PaperRAG dark research workspace illustration" className="h-44 w-full object-cover sm:h-52" />
          </div>
          <div className="mb-5 flex items-center justify-between">
            <div><p className="text-xs font-medium uppercase tracking-widest text-slate-500">Your research desk</p><h2 className="mt-1.5 text-xl font-semibold text-slate-100">A focused workspace</h2></div>
            <span className="rounded-full border border-indigo-500/30 bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-300">Up to 3 papers</span>
          </div>
          <div className="space-y-3">
            {['Find papers across research fields', 'Ask with page-level citations', 'Compare retrieval side by side'].map((item, index) => <div key={item} className="flex items-center gap-4 rounded-2xl border border-slate-800/80 bg-slate-950/75 p-4"><span className="grid size-9 shrink-0 place-items-center rounded-xl border border-slate-800 bg-slate-900 text-sm font-semibold text-indigo-300 shadow-sm">0{index + 1}</span><span className="text-sm font-medium text-slate-200">{item}</span><span className="ml-auto text-slate-500">↗</span></div>)}
          </div>
          <p className="mt-6 border-t border-slate-800 pt-5 text-xs leading-5 text-slate-400">Questions, retrieved paper text, and relevant messages from your other chats may be sent to Google Gemini automatically.</p>
        </div>
      </section>}
    </div>
  </main>
}

export default App
