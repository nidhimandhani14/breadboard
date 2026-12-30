// ─────────────────────────────────────────
// TAB SWITCHING
// ─────────────────────────────────────────

// Switches between Login and Signup tabs
function switchTab(tab) {
  document.querySelectorAll(".auth-tab").forEach(t => t.classList.remove("active"));
  document.querySelectorAll(".auth-form").forEach(f => f.classList.remove("active"));

  if (tab === "login") {
    document.querySelectorAll(".auth-tab")[0].classList.add("active");
    document.getElementById("loginForm").classList.add("active");
  } else {
    document.querySelectorAll(".auth-tab")[1].classList.add("active");
    document.getElementById("signupForm").classList.add("active");
  }
}

// ─────────────────────────────────────────
// LOGIN
// ─────────────────────────────────────────

async function login() {
  const email    = document.getElementById("loginEmail").value.trim();
  const password = document.getElementById("loginPassword").value;
  const errorEl  = document.getElementById("loginError");

  errorEl.textContent = "";

  if (!email || !password) {
    errorEl.textContent = "Please fill all fields.";
    return;
  }

  const formData = new URLSearchParams();
  formData.append("username", email);
  formData.append("password", password);

  try {
    const response = await fetch(`${API}/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: formData
    });

    if (response.ok) {
      const data = await response.json();

      localStorage.setItem("token", data.access_token);
      localStorage.setItem("refreshToken", data.refresh_token);
      localStorage.setItem("userName", data.name);

      window.location.href = "index.html";
    } else {
      errorEl.textContent = await errorDetail(response, "Login failed. Please try again.");
    }
  } catch (err) {
    errorEl.textContent = "Could not connect to server. Make sure the backend is running.";
  }
}

// ─────────────────────────────────────────
// SIGNUP
// ─────────────────────────────────────────

async function signup() {
  const name      = document.getElementById("signupName").value.trim();
  const email     = document.getElementById("signupEmail").value.trim();
  const password  = document.getElementById("signupPassword").value;
  const invite    = document.getElementById("signupInvite").value.trim();
  const errorEl   = document.getElementById("signupError");
  const successEl = document.getElementById("signupSuccess");

  errorEl.textContent   = "";
  successEl.textContent = "";

  // 1. Check for empty fields
  if (!name || !email || !password || !invite) {
    errorEl.textContent = "Please fill all fields.";
    return;
  }

  // 2. Validate Email Format using Regex
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(email)) {
    errorEl.textContent = "Please enter a valid email address (e.g., name@example.com).";
    return;
  }

  // 3. Validate Password Length
  if (password.length < 6) {
    errorEl.textContent = "Password must be at least 6 characters.";
    return;
  }

  try {
    const response = await fetch(`${API}/signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, password, invite_code: invite })
    });

    if (response.ok) {
      errorEl.textContent   = "";
      successEl.textContent = "Account created successfully. Please login.";

      document.getElementById("signupName").value     = "";
      document.getElementById("signupEmail").value    = "";
      document.getElementById("signupPassword").value = "";
      document.getElementById("signupInvite").value   = "";

      setTimeout(() => switchTab("login"), 1500);
    } else {
      errorEl.textContent = await errorDetail(response, "Signup failed. Please try again.");
    }
  } catch (err) {
    errorEl.textContent = "Could not connect to server. Make sure the backend is running.";
  }
}

// ─────────────────────────────────────────
// ENTER KEY SUPPORT
// ─────────────────────────────────────────

document.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    const loginFormActive = document.getElementById("loginForm").classList.contains("active");
    if (loginFormActive) {
      login();
    } else {
      signup();
    }
  }
});
