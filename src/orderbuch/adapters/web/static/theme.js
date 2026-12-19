// Switches the page between light, dark and the setting of the system. The choice lives only in
// the browser; the script in the head of base.html applies it before the first paint.
(function () {
  "use strict";

  const KEY = "orderbuch-theme";
  const NEXT = { light: "dark", dark: "system", system: "light" };
  const SHOWN = {
    light: { symbol: "☀", name: "Hell" },
    dark: { symbol: "☾", name: "Dunkel" },
    system: { symbol: "◐", name: "System" },
  };

  // A browser with blocked storage throws on the access itself; it switches but forgets.
  function stored() {
    try {
      const choice = localStorage.getItem(KEY);
      if (choice === "light" || choice === "dark") {
        return choice;
      }
    } catch (error) {
      // Nothing stored counts as the setting of the system.
    }
    return "system";
  }

  function keep(choice) {
    try {
      if (choice === "system") {
        localStorage.removeItem(KEY);
      } else {
        localStorage.setItem(KEY, choice);
      }
    } catch (error) {
      // The choice then holds until the next page only.
    }
  }

  // Without data-theme the media query of the stylesheet follows the system.
  function apply(choice) {
    if (choice === "system") {
      document.documentElement.removeAttribute("data-theme");
    } else {
      document.documentElement.setAttribute("data-theme", choice);
    }
  }

  function show(button, label, choice) {
    const text = "Darstellung: " + SHOWN[choice].name;
    button.textContent = SHOWN[choice].symbol;
    button.title = text;
    button.setAttribute("aria-label", text);
    label.textContent = text;
  }

  // The colours change through the stylesheet alone; the charts need to be told to redraw.
  function announce() {
    document.dispatchEvent(new Event("orderbuch:theme"));
  }

  const button = document.getElementById("theme-toggle");
  const label = document.getElementById("theme-label");
  if (!button || !label) {
    return;
  }
  let choice = stored();
  show(button, label, choice);

  button.addEventListener("click", function () {
    choice = NEXT[choice];
    keep(choice);
    apply(choice);
    show(button, label, choice);
    announce();
  });

  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", function () {
    if (choice === "system") {
      announce();
    }
  });
})();
