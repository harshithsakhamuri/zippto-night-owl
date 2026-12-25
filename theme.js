// Streamlit reads a visitor's theme from this key when the page loads, so switching saves the choice and reloads.
{
  const key = `stActiveTheme-${location.pathname}-v2`;
  const button = document.querySelector(".theme");
  const choose = (theme) => {
    localStorage.setItem(key, JSON.stringify(theme));
    location.reload();
  };
  button.onclick = () => choose(button.dataset.theme);
  // On a device set to light, Streamlit would start light. The page starts dark until the visitor chooses.
  if (button.dataset.theme === "Dark" && !/Light|Dark/.test(localStorage.getItem(key))) choose("Dark");
}
