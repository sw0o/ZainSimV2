try { document.documentElement.dataset.theme = localStorage.getItem('zainsim-theme') || 'dark' } catch (e) { document.documentElement.dataset.theme = 'dark' }
