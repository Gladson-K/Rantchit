const button = document.getElementById('confirm-link-btn');
if (button) {
  button.addEventListener('click', async () => {
    const tokenField = document.getElementById('confirm-token');
    const errorField = document.getElementById('confirm-error');
    button.disabled = true;
    try {
      const response = await fetch(button.dataset.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ confirm_token: tokenField.value }),
      });
      if (!response.ok) throw new Error('confirmation failed');
      const payload = await response.json();
      window.location.assign(payload.redirect_url);
    } catch (error) {
      button.disabled = false;
      if (errorField) errorField.textContent = 'Confirmation failed. Reload and try again.';
    }
  });
}
