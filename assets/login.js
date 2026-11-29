/* Readscore sign-in page: password visibility, demo fill, inline validation. */
(function () {
  "use strict";

  var DEMO_EMAIL = "cenius@cenius.ai";
  var DEMO_PASSWORD = "cenius";

  function setFieldError(input, message) {
    var field = input.closest(".field");
    if (!field) return;
    var error = field.querySelector(".field-error");
    if (!error) return;
    error.textContent = message || "";
    if (message) {
      input.setAttribute("aria-invalid", "true");
    } else {
      input.removeAttribute("aria-invalid");
    }
  }

  function initPasswordToggle() {
    var toggles = document.querySelectorAll("[data-toggle-password]");
    Array.prototype.forEach.call(toggles, function (toggle) {
      toggle.addEventListener("click", function () {
        var target = document.getElementById(toggle.getAttribute("data-toggle-password"));
        if (!target) return;
        var showing = target.getAttribute("type") === "text";
        target.setAttribute("type", showing ? "password" : "text");
        toggle.textContent = showing ? "Show" : "Hide";
        toggle.setAttribute("aria-pressed", showing ? "false" : "true");
        target.focus();
      });
    });
  }

  function initDemoFill() {
    var button = document.querySelector("[data-fill-demo]");
    var username = document.getElementById("username");
    var password = document.getElementById("password");
    var form = document.querySelector(".auth-form");
    if (!button || !username || !password || !form) return;
    button.addEventListener("click", function () {
      username.value = DEMO_EMAIL;
      password.value = DEMO_PASSWORD;
      setFieldError(username, "");
      setFieldError(password, "");
      var submit = form.querySelector("[data-submit]");
      if (submit) submit.focus();
    });
  }

  function initSubmitGuard() {
    var form = document.querySelector(".auth-form");
    if (!form) return;
    var username = document.getElementById("username");
    var password = document.getElementById("password");
    var submit = form.querySelector("[data-submit]");
    var pending = false;

    form.addEventListener("submit", function (event) {
      if (pending) {
        event.preventDefault();
        return;
      }
      var firstInvalid = null;
      if (username && !username.value.trim()) {
        setFieldError(username, "Enter your username or email.");
        firstInvalid = firstInvalid || username;
      } else if (username) {
        setFieldError(username, "");
      }
      if (password && !password.value) {
        setFieldError(password, "Enter your password.");
        firstInvalid = firstInvalid || password;
      } else if (password) {
        setFieldError(password, "");
      }
      if (firstInvalid) {
        event.preventDefault();
        firstInvalid.focus();
        return;
      }
      pending = true;
      if (submit) {
        submit.setAttribute("aria-busy", "true");
        submit.disabled = true;
        submit.textContent = "Signing in...";
      }
    });

    if (username) {
      username.addEventListener("input", function () {
        setFieldError(username, "");
      });
    }
    if (password) {
      password.addEventListener("input", function () {
        setFieldError(password, "");
      });
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initPasswordToggle();
    initDemoFill();
    initSubmitGuard();
  });
})();
