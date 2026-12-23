;(() => {
  const pageSize = 5

  function paginateSection(section) {
    const body = section.querySelector('.grant-snapshot-table tbody')
    if (!body) return

    const rows = Array.from(body.rows)
    if (rows.length <= pageSize) return

    const pageCount = Math.ceil(rows.length / pageSize)
    let page = 0
    const controls = document.createElement('div')
    controls.className = 'grant-snapshot-pagination'

    const status = document.createElement('span')
    status.className = 'grant-snapshot-pagination__status'
    status.setAttribute('aria-live', 'polite')

    const previous = document.createElement('button')
    previous.type = 'button'
    previous.textContent = '上一页'

    const next = document.createElement('button')
    next.type = 'button'
    next.textContent = '下一页'

    function renderPage() {
      const start = page * pageSize
      rows.forEach((row, index) => {
        row.style.display = index >= start && index < start + pageSize ? '' : 'none'
      })
      status.textContent = `第 ${page + 1} / ${pageCount} 页，共 ${rows.length} 条`
      previous.disabled = page === 0
      next.disabled = page === pageCount - 1
    }

    previous.addEventListener('click', () => {
      if (page === 0) return
      page -= 1
      renderPage()
    })
    next.addEventListener('click', () => {
      if (page >= pageCount - 1) return
      page += 1
      renderPage()
    })

    controls.append(status, previous, next)
    section.appendChild(controls)
    renderPage()
  }

  function initialize() {
    document.querySelectorAll('.grant-snapshot-section').forEach(paginateSection)
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initialize)
  } else {
    initialize()
  }
})()
