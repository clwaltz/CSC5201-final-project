const GATEWAY = location.hostname === 'localhost' || location.hostname === '127.0.0.1'
  ? `${location.protocol}//${location.hostname}:8000`
  : ''
const TOKEN_KEY = 'booktracker_token'
const USER_KEY = 'booktracker_user'
const STATUSES = [
  ['want_to_read', 'Want to read'],
  ['reading', 'Reading'],
  ['finished', 'Finished'],
]
const view = document.querySelector('#view')
const account = document.querySelector('#account')
const notice = document.querySelector('#notice')

let searchResults = []
let searchQuery = ''

function el(tag, className, text) {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text != null) node.textContent = text
  return node
}

function notify(message, kind) {
  notice.hidden = !message
  notice.textContent = message || ''
  notice.classList.toggle('ok', kind === 'ok')
}

function token() {
  return sessionStorage.getItem(TOKEN_KEY)
}

function currentUser() {
  try {
    return JSON.parse(sessionStorage.getItem(USER_KEY) || 'null')
  } catch {
    return null
  }
}

function setUser(user) {
  if (user) sessionStorage.setItem(USER_KEY, JSON.stringify(user))
  else sessionStorage.removeItem(USER_KEY)
}

function clearSession() {
  sessionStorage.removeItem(TOKEN_KEY)
  setUser(null)
  renderAccount()
}

function errorMessage(payload) {
  const detail = payload && payload.detail != null ? payload.detail : payload
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || JSON.stringify(item)).join('; ')
  }
  return 'Request failed'
}

async function api(method, path, body) {
  const headers = {}
  const hadToken = Boolean(token())
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (hadToken) headers.Authorization = `Bearer ${token()}`
  let response
  try {
    response = await fetch(`${GATEWAY}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    return { ok: false, status: 0, payload: { detail: 'Cannot reach the gateway at ' + GATEWAY } }
  }
  const text = await response.text()
  let payload = {}
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = { detail: text }
    }
  }
  if (response.status === 401 && hadToken && path !== '/auth/login') clearSession()
  return { ok: response.ok, status: response.status, payload }
}

function showError(result) {
  notify(`${result.status}: ${errorMessage(result.payload)}`)
  return false
}

function asList(value) {
  if (Array.isArray(value)) return value
  if (typeof value === 'string' && value.startsWith('[')) {
    try {
      const parsed = JSON.parse(value)
      if (Array.isArray(parsed)) return parsed
    } catch {
      return [value]
    }
  }
  if (value) return [value]
  return []
}

function people(value) {
  return asList(value).map((item) => (typeof item === 'string' ? item : item.name || '')).filter(Boolean).join(', ')
}

function cover(url) {
  if (!url || !/^https?:\/\//.test(url)) return el('div', 'cover placeholder')
  const image = el('img', 'cover')
  image.src = url
  image.alt = ''
  return image
}

function bookCard(book) {
  const card = el('article', 'book')
  card.append(cover(book.cover_url))
  card.append(el('h2', null, book.title))
  const by = people(book.authors)
  if (by) card.append(el('p', 'meta', by))
  if (book.first_publish_year) card.append(el('p', 'meta', String(book.first_publish_year)))
  if (token()) {
    const button = el('button', 'solid', 'Add to library')
    button.type = 'button'
    button.addEventListener('click', async () => {
      button.disabled = true
      const result = await api('POST', '/library', { book_id: book.id })
      button.disabled = false
      if (!result.ok) {
        showError(result)
        return
      }
      notify(`Added ${book.title}`, 'ok')
    })
    card.append(button)
  }
  return card
}

function currentView() {
  const name = location.hash.replace('#', '')
  if (['shelves', 'search', 'library', 'goals', 'stats', 'admin', 'account'].includes(name)) return name
  return 'shelves'
}

function renderAccount() {
  account.replaceChildren()
  const user = currentUser()
  if (!token() || !user) {
    const login = el('button', 'account-link', 'Log in')
    login.type = 'button'
    login.addEventListener('click', () => { location.hash = 'account' })
    account.append(login)
    syncAdminNav()
    return
  }
  account.append(el('span', null, user.display_name))
  const logout = el('button', 'account-link', 'Log out')
  logout.type = 'button'
  logout.addEventListener('click', () => {
    clearSession()
    location.hash = 'shelves'
    render()
  })
  account.append(logout)
  syncAdminNav()
}

function syncAdminNav() {
  const existing = document.querySelector('nav [data-view="admin"]')
  const isAdmin = Boolean(token() && currentUser()?.role === 'admin')
  if (!isAdmin) {
    if (existing) existing.remove()
    return
  }
  if (existing) return
  const button = el('button', null, 'Admin')
  button.type = 'button'
  button.dataset.view = 'admin'
  document.querySelector('nav').append(button)
}

function markNav() {
  const name = currentView()
  document.querySelectorAll('nav [data-view]').forEach((button) => {
    if (button.dataset.view === name) button.setAttribute('aria-current', 'page')
    else button.removeAttribute('aria-current')
  })
}

function requireUser() {
  if (token() && currentUser()) return true
  view.replaceChildren()
  view.append(el('h1', null, 'Log in'))
  view.append(el('p', 'lede', 'Shelves and search work without an account. Library, goals, and stats use your login.'))
  const button = el('button', 'solid', 'Log in')
  button.type = 'button'
  button.addEventListener('click', () => { location.hash = 'account' })
  view.append(button)
  return false
}

async function renderShelves() {
  view.append(el('h1', null, 'Explore Shelves'))
  view.append(el('p', 'lede', 'Popular books from various genres.'))
  const result = await api('GET', '/books/shelves')
  if (!result.ok) {
    showError(result)
    return
  }
  const shelves = result.payload.shelves || []
  if (!shelves.length) {
    view.append(el('p', null, 'No shelves yet. Search for a title to pull books in.'))
    return
  }
  shelves.forEach((shelf) => {
    const section = el('section', 'shelf')
    section.append(el('h2', null, String(shelf.name).replaceAll('_', ' ')))
    const row = el('div', 'shelf-row')
    ;(shelf.books || []).forEach((book) => row.append(bookCard(book)))
    section.append(row)
    view.append(section)
  })
}

function renderSearchForm() {
  const form = el('form', 'search-form')
  const input = el('input')
  input.type = 'search'
  input.name = 'q'
  input.placeholder = 'Title, author, or keyword'
  input.value = searchQuery
  input.required = true
  const button = el('button', 'solid', 'Search')
  button.type = 'submit'
  form.append(input, button)
  form.addEventListener('submit', async (event) => {
    event.preventDefault()
    searchQuery = input.value.trim()
    if (!searchQuery) return
    button.disabled = true
    button.textContent = 'Searching…'
    notify('')
    const result = await api('GET', `/books/search?q=${encodeURIComponent(searchQuery)}`)
    button.disabled = false
    button.textContent = 'Search'
    if (!result.ok) {
      showError(result)
      return
    }
    searchResults = result.payload.books || []
    render()
  })
  return form
}

async function renderSearch() {
  view.append(el('h1', null, 'Search'))
  view.append(el('p', 'lede', 'A new search asks Open Library, then stores the matches.'))
  view.append(renderSearchForm())
  if (!searchResults.length) return
  const grid = el('div', 'book-grid')
  searchResults.forEach((book) => grid.append(bookCard(book)))
  view.append(grid)
}

function ratingOptions(current) {
  const select = el('select', 'rating')
  const blank = el('option', null, 'No rating')
  blank.value = ''
  select.append(blank)
  let matched = current == null
  for (let i = 0; i <= 20; i += 1) {
    const value = (i * 0.25).toFixed(2)
    const option = el('option', null, value)
    option.value = value
    if (!matched && Number(current).toFixed(2) === value) {
      option.selected = true
      matched = true
    }
    select.append(option)
  }
  if (!matched) blank.selected = true
  return select
}

async function renderLibrary() {
  view.append(el('h1', null, 'Library'))
  if (!requireUser()) return
  const result = await api('GET', '/library')
  if (!result.ok) {
    showError(result)
    return
  }
  const entries = result.payload.entries || []
  if (!entries.length) {
    view.append(el('p', null, 'Nothing saved yet. Add a book from Search.'))
    return
  }
  const filterLabel = el('label', 'library-filter', 'View')
  const filter = el('select')
  ;[['', 'All'], ...STATUSES].forEach(([value, label]) => {
    const option = el('option', null, label)
    option.value = value
    if (value === libraryFilter) option.selected = true
    filter.append(option)
  })
  const list = el('div')
  filter.addEventListener('change', () => {
    libraryFilter = filter.value
    drawLibraryList(entries, list)
  })
  filterLabel.append(filter)
  view.append(filterLabel, list)
  drawLibraryList(entries, list)
}

let libraryFilter = ''

function drawLibraryList(entries, list) {
  list.replaceChildren()
  const visible = libraryFilter
    ? entries.filter((entry) => entry.status === libraryFilter)
    : entries.slice()
  if (!visible.length) {
    list.append(el('p', null, 'No books with that status.'))
    return
  }
  visible.forEach((entry) => {
    const card = el('article', 'entry')
    card.append(cover(entry.cover_url))
    const fields = el('div', 'entry-fields')
    fields.append(el('h2', null, entry.title))
    const by = people(entry.authors)
    if (by) fields.append(el('p', 'meta', by))

    const statusLabel = el('label', null, 'Status')
    const status = el('select', 'status')
    STATUSES.forEach(([value, label]) => {
      const option = el('option', null, label)
      option.value = value
      if (value === entry.status) option.selected = true
      status.append(option)
    })
    statusLabel.append(status)

    const yearLabel = el('label', 'finished-date', 'Year finished')
    const year = el('input')
    year.type = 'number'
    year.min = '1'
    year.max = '9999'
    year.placeholder = 'Optional'
    if (entry.finished_year != null) year.value = String(entry.finished_year)
    yearLabel.append(year)
    function showFinishedDate() {
      yearLabel.hidden = status.value !== 'finished'
    }
    status.addEventListener('change', showFinishedDate)
    showFinishedDate()

    const ratingLabel = el('label', null, 'Rating')
    const rating = ratingOptions(entry.rating)
    ratingLabel.append(rating)

    const save = el('button', 'solid', 'Save')
    save.type = 'button'
    save.addEventListener('click', async () => {
      save.disabled = true
      const saved = await api('PATCH', `/library/${entry.book_id}`, {
        status: status.value,
        rating: rating.value === '' ? null : Number(rating.value),
        finished_year: status.value === 'finished' && year.value !== '' ? Number(year.value) : null,
        finished_month: null,
        finished_day: null,
      })
      save.disabled = false
      if (!saved.ok) {
        showError(saved)
        return
      }
      notify('Saved', 'ok')
      entry.status = status.value
      entry.finished_year = saved.payload.finished_year ?? null
      drawLibraryList(entries, list)
    })
    const remove = el('button', 'text-button', 'Remove')
    remove.type = 'button'
    remove.addEventListener('click', async () => {
      remove.disabled = true
      const removed = await api('DELETE', `/library/${entry.book_id}`)
      if (!removed.ok) {
        remove.disabled = false
        showError(removed)
        return
      }
      notify('Removed', 'ok')
      const index = entries.findIndex((item) => item.book_id === entry.book_id)
      if (index >= 0) entries.splice(index, 1)
      drawLibraryList(entries, list)
    })
    const actions = el('div', 'actions')
    actions.append(save, remove)
    fields.append(statusLabel, yearLabel, ratingLabel, actions)
    card.append(fields)
    list.append(card)
  })
}

async function renderGoals() {
  view.append(el('h1', null, 'Goals'))
  if (!requireUser()) return
  const form = el('form', 'panel')
  const yearLabel = el('label', null, 'Year')
  const year = el('input')
  year.type = 'number'
  year.min = '2000'
  year.max = '2100'
  year.value = String(new Date().getFullYear())
  yearLabel.append(year)
  const targetLabel = el('label', null, 'Books to finish')
  const target = el('input')
  target.type = 'number'
  target.min = '1'
  target.value = '12'
  targetLabel.append(target)
  const submit = el('button', 'solid', 'Set goal')
  submit.type = 'submit'
  form.append(yearLabel, targetLabel, submit)
  const list = el('div')
  form.addEventListener('submit', async (event) => {
    event.preventDefault()
    submit.disabled = true
    const result = await api('POST', '/goals', {
      year: Number(year.value),
      target_books: Number(target.value),
    })
    submit.disabled = false
    if (!result.ok) {
      showError(result)
      return
    }
    notify('Goal saved', 'ok')
    await loadGoals(list)
  })
  view.append(form, list)
  await loadGoals(list)
}

async function loadGoals(list) {
  const result = await api('GET', '/goals')
  list.replaceChildren()
  if (!result.ok) {
    showError(result)
    return
  }
  const goals = result.payload.goals || []
  if (!goals.length) {
    list.append(el('p', null, 'No goal yet.'))
    return
  }
  goals.forEach((goal) => {
    list.append(el('p', null, `${goal.year}: ${goal.target_books} books`))
  })
}

const STAT_MEASURES = [
  ['books', 'Books'],
  ['average_rating', 'Average rating'],
]
const STAT_GROUPS = [
  ['status', 'status'],
  ['subject', 'subject'],
  ['author', 'author'],
  ['rating', 'rating'],
  ['finished_year', 'year finished'],
  ['publish_year', 'publish decade'],
]
let statsMeasure = 'books'
let statsGroup = 'status'

function statsFigure(breakdowns) {
  const figure = el('figure', 'figure')
  const title = el('h2')
  const controls = el('div', 'figure-controls')
  controls.append(el('span', null, 'Show'))
  const measure = el('select')
  STAT_MEASURES.forEach(([value, label]) => {
    const option = el('option', null, label)
    option.value = value
    if (value === statsMeasure) option.selected = true
    measure.append(option)
  })
  controls.append(measure, el('span', null, 'per'))
  const group = el('select')
  const chart = el('div', 'chart')
  const note = el('p', 'meta')

  function groupsFor(measureValue) {
    return STAT_GROUPS.filter(([value]) => measureValue !== 'average_rating' || value !== 'rating')
  }

  function draw() {
    statsMeasure = measure.value
    const choices = groupsFor(statsMeasure)
    if (!choices.some(([value]) => value === statsGroup)) statsGroup = choices[0][0]
    group.replaceChildren()
    choices.forEach(([value, label]) => {
      const option = el('option', null, label)
      option.value = value
      if (value === statsGroup) option.selected = true
      group.append(option)
    })
    statsGroup = group.value
    const measureLabel = STAT_MEASURES.find(([value]) => value === statsMeasure)[1]
    const groupLabel = choices.find(([value]) => value === statsGroup)[1]
    title.textContent = `${measureLabel} per ${groupLabel}`
    chart.replaceChildren()
    note.textContent = ''
    const points = breakdowns && breakdowns[statsMeasure] && breakdowns[statsMeasure][statsGroup]
    if (!points) {
      chart.append(el('p', null, 'Restart the library service, then open this page again.'))
      return
    }
    if (!points.length) {
      chart.append(el('p', null, 'Nothing to chart for that choice.'))
      return
    }
    const max = Math.max(...points.map((point) => Number(point.value)), statsMeasure === 'average_rating' ? 5 : 1)
    const scroll = statsGroup === 'subject' || statsGroup === 'author'
    const list = el('div', scroll ? 'chart-scroll' : null)
    points.forEach((point) => {
      const row = el('div', 'chart-row')
      const label = el('span', 'label', point.label)
      label.title = point.label
      const track = el('div', 'bar')
      const fill = el('span')
      const value = Number(point.value)
      fill.style.width = max === 0 ? '0%' : `${(value / max) * 100}%`
      track.append(fill)
      const shown = statsMeasure === 'average_rating' ? value.toFixed(2) : String(value)
      row.append(label, track, el('span', null, shown))
      list.append(row)
    })
    chart.append(list)
    if (statsGroup === 'author') {
      note.textContent = 'A book with several authors is counted once for each.'
    }
  }

  measure.addEventListener('change', draw)
  group.addEventListener('change', () => {
    statsGroup = group.value
    draw()
  })
  controls.append(group)
  figure.append(title, controls, chart, note)
  draw()
  return figure
}

function metric(label, value) {
  const box = el('div', 'metric')
  box.append(el('span', 'meta', label))
  box.append(el('strong', null, value))
  return box
}

async function renderStats() {
  view.append(el('h1', null, 'Reading stats'))
  if (!requireUser()) return
  const result = await api('GET', '/stats/reading')
  if (!result.ok) {
    showError(result)
    return
  }
  const stats = result.payload
  const metrics = el('div', 'metrics')
  metrics.append(metric('Finished', String(stats.books_finished)))
  metrics.append(metric('In progress', String(stats.books_in_progress)))
  metrics.append(metric('Finished this year', String(stats.finished_this_year)))
  const progress = stats.goal_progress == null ? 'No goal' : `${Math.round(Number(stats.goal_progress) * 100)}%`
  metrics.append(metric('Goal progress', progress))
  const average = stats.average_rating == null ? 'None' : Number(stats.average_rating).toFixed(2)
  metrics.append(metric('Average rating', average))
  view.append(metrics)
  view.append(statsFigure(stats.breakdowns))

  view.append(el('h2', null, 'Top subjects'))
  const subjects = stats.top_subjects || []
  if (!subjects.length) view.append(el('p', null, 'No subjects yet.'))
  else {
    const chips = el('ul', 'chips')
    subjects.forEach((subject) => chips.append(el('li', null, subject)))
    view.append(chips)
  }

  view.append(el('h2', null, 'Ratings'))
  const distribution = stats.ratings_distribution || {}
  const rows = Object.entries(distribution)
    .map(([star, count]) => [Number(star), Number(count)])
    .filter(([, count]) => count > 0)
    .sort((a, b) => b[0] - a[0])
  if (!rows.length) {
    view.append(el('p', null, 'No ratings yet.'))
    return
  }
  const max = Math.max(...rows.map(([, count]) => count))
  rows.forEach(([star, count]) => {
    const row = el('div', 'bar-row')
    row.append(el('span', null, star.toFixed(2)))
    const track = el('div', 'bar')
    const fill = el('span')
    fill.style.width = `${(count / max) * 100}%`
    track.append(fill)
    row.append(track, el('span', null, String(count)))
    view.append(row)
  })
}

function field(labelText, input) {
  const label = el('label', null, labelText)
  label.append(input)
  return label
}

function renderAccountPage() {
  view.append(el('h1', null, 'Account'))
  if (token() && currentUser()) {
    view.append(el('p', null, `Signed in as ${currentUser().display_name}.`))
    return
  }
  const panels = el('div', 'panels')

  const login = el('form', 'panel')
  login.append(el('h2', null, 'Log in'))
  const email = el('input')
  email.type = 'email'
  email.required = true
  const password = el('input')
  password.type = 'password'
  password.required = true
  const submit = el('button', 'solid', 'Log in')
  submit.type = 'submit'
  login.append(field('Email', email), field('Password', password), submit)
  login.addEventListener('submit', async (event) => {
    event.preventDefault()
    submit.disabled = true
    const result = await api('POST', '/auth/login', { email: email.value, password: password.value })
    if (!result.ok) {
      submit.disabled = false
      showError(result)
      return
    }
    sessionStorage.setItem(TOKEN_KEY, result.payload.access_token)
    const me = await api('GET', '/auth/me')
    if (me.ok) setUser(me.payload)
    renderAccount()
    notify('Logged in', 'ok')
    location.hash = 'library'
  })

  const register = el('form', 'panel')
  register.append(el('h2', null, 'Register'))
  const regEmail = el('input')
  regEmail.type = 'email'
  regEmail.required = true
  const regName = el('input')
  regName.required = true
  const regPassword = el('input')
  regPassword.type = 'password'
  regPassword.required = true
  const create = el('button', 'solid', 'Create account')
  create.type = 'submit'
  register.append(
    field('Email', regEmail),
    field('Display name', regName),
    field('Password', regPassword),
    create,
  )
  register.addEventListener('submit', async (event) => {
    event.preventDefault()
    create.disabled = true
    const result = await api('POST', '/auth/register', {
      email: regEmail.value,
      password: regPassword.value,
      display_name: regName.value,
    })
    create.disabled = false
    if (!result.ok) {
      showError(result)
      return
    }
    notify('Account created. Log in with that email.', 'ok')
    email.value = regEmail.value
  })

  panels.append(login, register)
  view.append(panels)
}

async function renderAdmin() {
  view.append(el('h1', null, 'Endpoint usage'))
  if (!token() || currentUser()?.role !== 'admin') {
    view.append(el('p', null, 'This page is only for the admin account.'))
    return
  }
  const result = await api('GET', '/admin/usage')
  if (!result.ok) {
    showError(result)
    return
  }
  const rows = result.payload.usage || []
  if (!rows.length) {
    view.append(el('p', null, 'No calls recorded yet. Use the site, then open this page again.'))
    return
  }
  const table = el('table', 'usage')
  const head = el('tr')
  ;['Method', 'Path', 'Calls', 'Avg ms', 'Last called'].forEach((label) => head.append(el('th', null, label)))
  table.append(head)
  rows.forEach((row) => {
    const line = el('tr')
    const when = row.last_called_at ? String(row.last_called_at).replace('T', ' ') : ''
    ;[row.method, row.path, row.calls, row.avg_latency_ms, when].forEach((value) => {
      line.append(el('td', null, value == null ? '' : String(value)))
    })
    table.append(line)
  })
  view.append(table)
}

async function render() {
  if (location.protocol === 'file:') {
    view.replaceChildren(el('p', null, 'Open this folder with a local server. From the web directory, run: uv run --project ../client python -m http.server 8080'))
    return
  }
  notify('')
  markNav()
  view.replaceChildren()
  const name = currentView()
  if (name === 'shelves') await renderShelves()
  else if (name === 'search') await renderSearch()
  else if (name === 'library') await renderLibrary()
  else if (name === 'goals') await renderGoals()
  else if (name === 'stats') await renderStats()
  else if (name === 'admin') await renderAdmin()
  else renderAccountPage()
}

document.querySelector('header').addEventListener('click', (event) => {
  const button = event.target.closest('[data-view]')
  if (!button) return
  location.hash = button.dataset.view
})

window.addEventListener('hashchange', render)
renderAccount()
render()
