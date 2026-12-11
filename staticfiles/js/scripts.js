$(".phone__mask").mask("+7 (999) 999 - 99 - 99");

(function () {
    'use strict'
    var forms = document.querySelectorAll('.needs-validation')

    Array.prototype.slice.call(forms)
        .forEach(function (form) {
            form.addEventListener('submit', function (event) {
                if (!form.checkValidity()) {
                    event.preventDefault()
                    event.stopPropagation()
                }

                form.classList.add('was-validated')
            }, false)
        })
})()


$(document).ready(function () {
    var owl = $('.slider');
    owl.owlCarousel({
        margin: 0,
        nav: true,
        dots: true,
        autoHeight: true,
        loop: true,
        items: 1
    });
})


$(document).ready(function () {
    var owl = $('.carousel__1');
    owl.owlCarousel({
        nav: true,
        dots: true,
        autoHeight: true,
        loop: true,
        responsive: {
            0: {
                items: 2,
                margin: 12,
            },
            576: {
                items: 2,
                margin: 12,
            },
            768: {
                items: 3,
                margin: 24,
            },
            1200: {
                items: 4,
                margin: 24,
            }
        }
    });
})


$(document).ready(function () {
    var owl = $('.carousel__2');
    owl.owlCarousel({
        nav: true,
        dots: true,
        autoHeight: true,
        loop: true,
        responsive: {
            0: {
                items: 1.2,
                margin: 0,
            },
            576: {
                items: 1.2,
                margin: 0,
            },
            768: {
                items: 3,
                margin: 24,
            },
            1200: {
                items: 4,
                margin: 24,
            }
        }
    });
})


$(document).ready(function () {
    $("a.topLink").click(function () {
        $("html, body").animate({
            scrollTop: $($(this).attr("href")).offset().top + "px"
        }, {
            duration: 0,
            easing: "swing"
        });
        return false;
    });
});


$(function () {
    $(window).scroll(function () {
        var top = $(document).scrollTop();
        if (top > 40) $('.head').addClass('head_fixed');
        else $('.head').removeClass('head_fixed');
    });
});


$(function () {
    AOS.init({
        duration: 1500,
        offset: 0,
        once: false
    });
});

(function () {
    // Элементы
    const progressBar = document.getElementById('progressBar');
    const indicator = document.getElementById('scrollIndicator');

    // Флаг для оптимизации (чтобы не обновлять лишний раз)
    let ticking = false;

    // Функция обновления прогресса
    function updateProgress() {
        // Высота всего документа с учётом прокрутки
        const scrollTop = window.scrollY || document.documentElement.scrollTop || 0;
        // Полная высота страницы (включая прокручиваемую часть)
        const scrollHeight = document.documentElement.scrollHeight;
        // Высота видимой области окна
        const clientHeight = document.documentElement.clientHeight;

        // Максимально возможная прокрутка
        const maxScroll = scrollHeight - clientHeight;

        // Если страница не прокручивается или вмещается в экран — 0%
        let percent = 0;
        if (maxScroll > 0) {
            percent = (scrollTop / maxScroll) * 100;
            // Ограничим от 0 до 100 (на случай дробей)
            percent = Math.min(100, Math.max(0, percent));
        }

        // Применяем ширину
        progressBar.style.width = percent + '%';
    }

    // Обработчик события scroll с использованием requestAnimationFrame
    function onScroll() {
        if (!ticking) {
            window.requestAnimationFrame(function () {
                updateProgress();
                ticking = false;
            });
            ticking = true;
        }
    }

    // Подписываемся на событие прокрутки
    window.addEventListener('scroll', onScroll, { passive: true });

    // Также обновляем при изменении размера окна (чтобы пересчитать проценты)
    window.addEventListener('resize', function () {
        // при ресайзе обновляем сразу (без rAF, чтобы не накапливать)
        updateProgress();
    }, { passive: true });

    // Вызываем один раз при загрузке, чтобы установить начальное состояние (0%)
    updateProgress();
})();


function toggleVideoSound(button) {
    const container = button.closest('.video__review');
    const video = container.querySelector('.video__player');

    if (!video) return;

    const isMuted = video.muted;

    // Выключаем звук у остальных видео
    document.querySelectorAll('.video__player').forEach(item => {
        item.muted = true;
    });

    // Возвращаем всем кнопкам иконку выключенного звука
    document.querySelectorAll('.video__mute').forEach(item => {
        item.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg"
                 width="24" height="24"
                 fill="currentColor"
                 class="bi bi-volume-mute"
                 viewBox="0 0 16 16">
                <path d="M6.717 3.55A.5.5 0 0 1 7 4v8a.5.5 0 0 1-.812.39L3.825 10.5H1.5A.5.5 0 0 1 1 10V6a.5.5 0 0 1 .5-.5h2.325l2.363-1.89a.5.5 0 0 1 .529-.06M6 5.04 4.312 6.39A.5.5 0 0 1 4 6.5H2v3h2a.5.5 0 0 1 .312.11L6 10.96zm7.854.606a.5.5 0 0 1 0 .708L12.207 8l1.647 1.646a.5.5 0 0 1-.708.708L11.5 8.707l-1.646 1.647a.5.5 0 0 1-.708-.708L10.793 8 9.146 6.354a.5.5 0 1 1 .708-.708L11.5 7.293l1.646-1.647a.5.5 0 0 1 .708 0"/>
            </svg>
        `;
        item.setAttribute('aria-label', 'Включить звук');
    });

    // Если звук был выключен — включаем
    if (isMuted) {
        video.muted = false;

        button.innerHTML = `
            <svg xmlns="http://www.w3.org/2000/svg"
                 width="24" height="24"
                 fill="currentColor"
                 class="bi bi-volume-up"
                 viewBox="0 0 16 16">
                <path d="M11.536 14.01A8.47 8.47 0 0 0 14.026 8a8.47 8.47 0 0 0-2.49-6.01l-.708.707A7.48 7.48 0 0 1 13.025 8c0 2.071-.84 3.946-2.197 5.303z"/>
                <path d="M10.121 12.596A6.48 6.48 0 0 0 12.025 8a6.48 6.48 0 0 0-1.904-4.596l-.707.707A5.48 5.48 0 0 1 11.025 8a5.48 5.48 0 0 1-1.61 3.89z"/>
                <path d="M10.025 8a4.5 4.5 0 0 1-1.318 3.182L8 10.475A3.5 3.5 0 0 0 9.025 8c0-.966-.392-1.841-1.025-2.475l.707-.707A4.5 4.5 0 0 1 10.025 8M7 4a.5.5 0 0 0-.812-.39L3.825 5.5H1.5A.5.5 0 0 0 1 6v4a.5.5 0 0 0 .5.5h2.325l2.363 1.89A.5.5 0 0 0 7 12zM4.312 6.39 6 5.04v5.92L4.312 9.61A.5.5 0 0 0 4 9.5H2v-3h2a.5.5 0 0 0 .312-.11"/>
            </svg>
        `;

        button.setAttribute('aria-label', 'Выключить звук');
    }
}