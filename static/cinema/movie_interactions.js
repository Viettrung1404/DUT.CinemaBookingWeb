(() => {
  const getCookie = (name) => {
    if (!document.cookie) return null;
    const cookies = document.cookie.split(';').map(c => c.trim());
    for (const cookie of cookies) {
      if (cookie.startsWith(name + '=')) {
        return decodeURIComponent(cookie.substring(name.length + 1));
      }
    }
    return null;
  };

  const csrftoken = getCookie('csrftoken');

  const postForm = async (url, formData) => {
    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'X-CSRFToken': csrftoken || '',
        'X-Requested-With': 'XMLHttpRequest',
      },
      body: formData,
    });

    if (response.redirected) {
      return { redirected: true, url: response.url };
    }

    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      const data = await response.json();
      return { ok: response.ok, status: response.status, data };
    }

    const text = await response.text();
    return { ok: response.ok, status: response.status, text };
  };

  const setFavoriteState = (button, isFavorite) => {
    button.setAttribute('aria-pressed', isFavorite ? 'true' : 'false');
    const icon = button.querySelector('[data-favorite-icon]');
    if (!icon) return;

    icon.classList.remove('text-red-400', 'text-gray-300', 'text-gray-400');
    icon.classList.add(isFavorite ? 'text-red-400' : 'text-gray-400');
  };

  const initFavoriteButtons = () => {
    document.querySelectorAll('[data-favorite-toggle]').forEach((button) => {
      const initial = button.getAttribute('data-initial-favorite');
      if (initial === 'true') {
        setFavoriteState(button, true);
        return;
      }
      if (initial === 'false') {
        setFavoriteState(button, false);
        return;
      }

      const icon = button.querySelector('[data-favorite-icon]');
      const isFavorite = !!icon?.classList.contains('text-red-400');
      setFavoriteState(button, isFavorite);
    });
  };

  document.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-favorite-toggle]');
    if (!button) return;

    event.preventDefault();
    event.stopPropagation();

    const isAuthenticated = button.getAttribute('data-authenticated') === 'true';
    const loginUrl = button.getAttribute('data-login-url');
    if (!isAuthenticated) {
      if (loginUrl) window.location.href = loginUrl;
      return;
    }

    const url = button.getAttribute('data-favorite-url');
    if (!url) return;

    button.disabled = true;
    try {
      const result = await postForm(url, new FormData());
      if (result.redirected) {
        window.location.href = result.url;
        return;
      }
      if (!result.ok) {
        const message = result.data?.error || 'Không thể cập nhật yêu thích.';
        // eslint-disable-next-line no-console
        console.error(message);
        return;
      }

      setFavoriteState(button, !!result.data?.is_favorite);
    } catch (err) {
      // eslint-disable-next-line no-console
      console.error(err);
    } finally {
      button.disabled = false;
    }
  });

  const initStarPicker = () => {
    document.querySelectorAll('[data-star-picker]').forEach((container) => {
      container.addEventListener('click', (event) => {
        const starBtn = event.target.closest('[data-star]');
        if (!starBtn) return;

        event.preventDefault();

        const rating = Number(starBtn.getAttribute('data-star') || 0);
        const form = container.closest('form');
        if (!form) return;

        const input = form.querySelector('#movie-review-rating');
        if (input) input.value = String(rating);

        container.querySelectorAll('[data-star]').forEach((btn) => {
          const value = Number(btn.getAttribute('data-star') || 0);
          const svg = btn.querySelector('svg');
          if (!svg) return;
          svg.classList.toggle('text-amber-400', value <= rating);
          svg.classList.toggle('text-gray-600', value > rating);
        });
      });
    });
  };

  const getReviewsList = () => document.getElementById('reviews-list');

  const getReviewsFilterSelect = () => document.querySelector('[data-reviews-stars-filter]');

  const getReviewsState = (list) => {
    const page = Number(list?.dataset?.reviewsPage || 1) || 1;
    const stars = String(list?.dataset?.reviewsStars || '');
    return { page, stars };
  };

  const setReviewsState = (list, { page, stars }) => {
    if (!list) return;
    if (typeof page !== 'undefined') list.dataset.reviewsPage = String(page);
    if (typeof stars !== 'undefined') list.dataset.reviewsStars = String(stars || '');

    const select = getReviewsFilterSelect();
    if (select && typeof stars !== 'undefined') {
      select.value = String(stars || '');
    }
  };

  const buildReviewsUrl = (baseUrl, { page, stars }) => {
    const url = new URL(baseUrl, window.location.origin);
    url.searchParams.set('page', String(page || 1));
    if (stars) {
      url.searchParams.set('stars', String(stars));
    } else {
      url.searchParams.delete('stars');
    }
    return url.toString();
  };

  const applyReviewsData = (list, data) => {
    const avgEl = document.getElementById('review-avg-rating');
    const countEl = document.getElementById('review-count');
    if (avgEl && typeof data?.avg_rating !== 'undefined') {
      avgEl.textContent = String(data.avg_rating);
    }
    if (countEl && typeof data?.review_count !== 'undefined') {
      countEl.textContent = String(data.review_count);
    }

    if (list && typeof data?.reviews_html === 'string') {
      list.innerHTML = data.reviews_html;
    }

    setReviewsState(list, {
      page: typeof data?.page !== 'undefined' ? data.page : undefined,
      stars: typeof data?.stars !== 'undefined' ? data.stars : undefined,
    });
  };

  const refreshReviews = async (list) => {
    if (!list) return;

    const baseUrl = list.getAttribute('data-reviews-poll-url');
    if (!baseUrl) return;

    const state = getReviewsState(list);
    const url = buildReviewsUrl(baseUrl, state);

    const response = await fetch(url, {
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
      },
    });
    if (!response.ok) return;

    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) return;

    const data = await response.json();
    if (!data?.ok) return;
    applyReviewsData(list, data);
  };

  const resetReviewForm = () => {
    const form = document.querySelector('form[data-review-form]');
    if (!form) return;

    const ratingInput = form.querySelector('#movie-review-rating');
    const commentInput = form.querySelector('#movie-review-comment');
    const submitBtn = form.querySelector('button[type="submit"]');

    if (ratingInput) ratingInput.value = '';
    if (commentInput) commentInput.value = '';

    const picker = form.querySelector('[data-star-picker]');
    if (picker) {
      picker.querySelectorAll('[data-star]').forEach((btn) => {
        const svg = btn.querySelector('svg');
        if (!svg) return;
        svg.classList.remove('text-amber-400');
        svg.classList.add('text-gray-600');
      });
    }

    if (submitBtn) submitBtn.textContent = 'Gửi đánh giá';
  };

  const setReviewSubmitLabel = (hasReview) => {
    const form = document.querySelector('form[data-review-form]');
    if (!form) return;
    const submitBtn = form.querySelector('button[type="submit"]');
    if (!submitBtn) return;
    submitBtn.textContent = hasReview ? 'Sửa đánh giá' : 'Gửi đánh giá';
  };

  const initReviewForm = () => {
    document.querySelectorAll('form[data-review-form]').forEach((form) => {
      form.addEventListener('submit', async (event) => {
        event.preventDefault();

        const ratingInput = form.querySelector('#movie-review-rating');
        const commentInput = form.querySelector('#movie-review-comment');
        const errorEl = form.querySelector('#movie-review-error');
        const successEl = form.querySelector('#movie-review-success');
        const submitBtn = form.querySelector('button[type="submit"]');

        const rating = Number(ratingInput?.value || 0);
        const comment = String(commentInput?.value || '');

        if (errorEl) {
          errorEl.textContent = '';
          errorEl.classList.add('hidden');
        }
        if (successEl) {
          successEl.classList.add('hidden');
        }

        if (!rating || rating < 1 || rating > 5) {
          if (errorEl) {
            errorEl.textContent = 'Vui lòng chọn số sao (1–5).';
            errorEl.classList.remove('hidden');
          }
          return;
        }

        const action = form.getAttribute('action');
        if (!action) return;

        const fd = new FormData();
        fd.set('rating', String(rating));
        fd.set('comment', comment);

        const list = getReviewsList();
        const state = getReviewsState(list);
        fd.set('page', String(state.page || 1));
        fd.set('stars', String(state.stars || ''));

        submitBtn && (submitBtn.disabled = true);

        try {
          const result = await postForm(action, fd);
          if (result.redirected) {
            window.location.href = result.url;
            return;
          }

          if (!result.ok) {
            const message = result.data?.error || 'Không thể gửi đánh giá.';
            if (errorEl) {
              errorEl.textContent = message;
              errorEl.classList.remove('hidden');
            }
            return;
          }

          applyReviewsData(list, result.data);
          setReviewSubmitLabel(true);

          if (successEl) {
            successEl.classList.remove('hidden');
            setTimeout(() => successEl.classList.add('hidden'), 2000);
          }
        } catch (err) {
          // eslint-disable-next-line no-console
          console.error(err);
          if (errorEl) {
            errorEl.textContent = 'Có lỗi xảy ra. Vui lòng thử lại.';
            errorEl.classList.remove('hidden');
          }
        } finally {
          submitBtn && (submitBtn.disabled = false);
        }
      });
    });
  };

  const initReviewControls = () => {
    const list = getReviewsList();
    if (!list) return;

    const select = getReviewsFilterSelect();
    if (select) {
      select.addEventListener('change', () => {
        setReviewsState(list, { page: 1, stars: select.value });
        refreshReviews(list);
      });
    }

    document.addEventListener('click', async (event) => {
      const pageLink = event.target.closest('[data-reviews-go-page]');
      if (pageLink) {
        event.preventDefault();
        const page = Number(pageLink.getAttribute('data-reviews-go-page') || 1) || 1;
        setReviewsState(list, { page });
        refreshReviews(list);
        return;
      }

      const deleteBtn = event.target.closest('[data-review-delete-url]');
      if (!deleteBtn) return;

      event.preventDefault();
      event.stopPropagation();

      const url = deleteBtn.getAttribute('data-review-delete-url');
      if (!url) return;

      if (!window.confirm('Bạn có chắc muốn xóa bình luận của bạn?')) return;

      deleteBtn.disabled = true;
      try {
        const state = getReviewsState(list);
        const fd = new FormData();
        fd.set('page', String(state.page || 1));
        fd.set('stars', String(state.stars || ''));

        const result = await postForm(url, fd);
        if (result.redirected) {
          window.location.href = result.url;
          return;
        }
        if (!result.ok) {
          // eslint-disable-next-line no-console
          console.error(result.data?.error || 'Không thể xóa bình luận.');
          return;
        }

        applyReviewsData(list, result.data);
        resetReviewForm();
        setReviewSubmitLabel(false);
      } catch (err) {
        // eslint-disable-next-line no-console
        console.error(err);
      } finally {
        deleteBtn.disabled = false;
      }
    });
  };

  const initReviewPolling = () => {
    const list = document.querySelector('[data-reviews-poll-url]');
    if (!list) return;

    const baseUrl = list.getAttribute('data-reviews-poll-url');
    if (!baseUrl) return;

    let lastSignature = '';

    const tick = async () => {
      try {
        const state = getReviewsState(list);
        const url = buildReviewsUrl(baseUrl, state);

        const response = await fetch(url, {
          headers: {
            'X-Requested-With': 'XMLHttpRequest',
          },
        });
        if (!response.ok) return;

        const contentType = response.headers.get('content-type') || '';
        if (!contentType.includes('application/json')) return;

        const data = await response.json();
        if (!data?.ok) return;

        const signature = `${state.page}|${state.stars}|${data.latest_updated || ''}|${data.review_count || 0}|${typeof data.avg_rating !== 'undefined' ? data.avg_rating : ''}`;
        if (signature === lastSignature) return;

        applyReviewsData(list, data);
        lastSignature = signature;
      } catch {
        // ignore transient network errors
      }
    };

    setInterval(tick, 10000);
  };

  document.addEventListener('DOMContentLoaded', () => {
    initFavoriteButtons();
    initStarPicker();
    initReviewForm();
    initReviewControls();
    initReviewPolling();
  });
})();
