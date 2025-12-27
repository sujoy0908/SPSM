document.addEventListener('DOMContentLoaded', () => {

    // =========================================
    // 1. THEME INITIALIZATION
    // =========================================
    const themeBtnIcon = document.querySelector('.theme-switch i');
    if (localStorage.getItem('theme') === 'dark') {
        if (themeBtnIcon) themeBtnIcon.classList.replace('fa-moon', 'fa-sun');
    }

    // =========================================
    // 2. AUTO-DISMISS ALERTS
    // =========================================
    const alerts = document.querySelectorAll('.alert');
    if (alerts.length > 0) {
        setTimeout(() => {
            alerts.forEach(alert => {
                alert.style.transition = "opacity 0.5s ease";
                alert.style.opacity = "0";
                setTimeout(() => alert.style.display = 'none', 500);
            });
        }, 3000);
    }

    // =========================================
    // 3. CHARTS LOGIC
    // =========================================
    const roleCanvas = document.getElementById('roleChart');
    const statusCanvas = document.getElementById('statusChart');

    if (roleCanvas && statusCanvas) {
        const getStyle = (varName) => getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
        let textColor = getStyle('--chart-text');
        let gridColor = getStyle('--chart-grid');

        const roleLabels = JSON.parse(roleCanvas.dataset.labels);
        const roleValues = JSON.parse(roleCanvas.dataset.values);

        new Chart(roleCanvas.getContext('2d'), {
            type: 'doughnut',
            data: {
                labels: roleLabels,
                datasets: [{
                    data: roleValues,
                    backgroundColor: ['#2ecc71', '#3498db', '#e74c3c'],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: textColor } } }
            }
        });

        const statusLabels = JSON.parse(statusCanvas.dataset.labels);
        const statusValues = JSON.parse(statusCanvas.dataset.values);

        new Chart(statusCanvas.getContext('2d'), {
            type: 'bar',
            data: {
                labels: statusLabels,
                datasets: [{
                    label: 'Projects',
                    data: statusValues,
                    backgroundColor: ['#f1c40f', '#2ecc71', '#e74c3c'],
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { color: textColor, stepSize: 1 },
                        grid: { color: gridColor }
                    },
                    x: { ticks: { color: textColor }, grid: { display: false } }
                },
                plugins: { legend: { display: false } }
            }
        });
    }

    // =========================================
    // 4. COUNTDOWN TIMER
    // =========================================
    const countdownElement = document.getElementById('countdown');
    if (countdownElement) {
        const deadlineStr = countdownElement.dataset.deadline;
        if (deadlineStr) {
            const dest = new Date(deadlineStr).getTime();
            const updateTimer = () => {
                const now = new Date().getTime();
                const dist = dest - now;
                if (dist < 0) {
                    countdownElement.innerHTML = "CLOSED";
                    countdownElement.style.color = "var(--danger)";
                    clearInterval(timerInterval);
                } else {
                    const d = Math.floor(dist / (1000 * 60 * 60 * 24));
                    const h = Math.floor((dist % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
                    countdownElement.innerHTML = `${d}d ${h}h`;
                }
            };
            updateTimer();
            const timerInterval = setInterval(updateTimer, 1000);
        }
    }

    // =========================================
    // 5. ANIMATION TRIGGERS (Stagger)
    // =========================================
    const tableRows = document.querySelectorAll('tbody tr');
    tableRows.forEach((row, index) => {
        row.classList.add('table-row-anim');
        row.style.animationDelay = `${index * 0.05}s`;
    });

    const notices = document.querySelectorAll('.notice-item');
    notices.forEach((notice, index) => {
        notice.style.opacity = '0';
        notice.style.animation = `fadeInUp 0.5s ease forwards ${index * 0.1}s`;
    });

    const stats = document.querySelectorAll('.stat-value');
    stats.forEach(stat => {
        const target = +stat.innerText;
        if(target === 0) return;
        const speed = 200;
        const updateCount = () => {
            const count = +stat.innerText.replace(/,/g, '');
            const inc = target / speed;
            if (count < target) {
                stat.innerText = Math.ceil(count + inc);
                setTimeout(updateCount, 15);
            } else {
                stat.innerText = target;
            }
        };
        stat.innerText = '0';
        updateCount();
    });

    // =========================================
    // 6. FORM LOADING SPINNER TRIGGER
    // =========================================
    const loader = document.getElementById('global-loader');
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (this.checkValidity()) {
                // If deletion, don't show loader (too fast)
                if (this.action.includes('delete')) return;

                if(loader) {
                    loader.style.display = 'flex';
                    loader.style.animation = 'fadeIn 0.3s ease';
                }
            }
        });
    });

});

// =========================================
// 7. GLOBAL UTILS
// =========================================
function toggleTheme() {
    const btnIcon = document.querySelector('.theme-switch i');
    const root = document.documentElement;
    if (root.getAttribute('data-theme') === 'dark') {
        root.setAttribute('data-theme', 'light');
        localStorage.setItem('theme', 'light');
        if (btnIcon) btnIcon.classList.replace('fa-sun', 'fa-moon');
    } else {
        root.setAttribute('data-theme', 'dark');
        localStorage.setItem('theme', 'dark');
        if (btnIcon) btnIcon.classList.replace('fa-moon', 'fa-sun');
    }
}
