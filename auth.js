var apiBase = 'http://127.0.0.1:5201';
var signupStateKey = 'aiba_signup_state';
var audioContext = null;

function getPageId() {
    return (document.body && document.body.getAttribute('data-page')) || '';
}

function showError(message) {
    var box = document.getElementById('authError');
    if (!box) return;
    box.style.display = 'block';
    box.textContent = message || 'Something went wrong.';
}

function clearError() {
    var box = document.getElementById('authError');
    if (!box) return;
    box.style.display = 'none';
    box.textContent = '';
}

function showSuccess(message) {
    var box = document.getElementById('authSuccess');
    if (!box) return;
    box.style.display = 'block';
    box.textContent = message || 'Success.';
}

function clearSuccess() {
    var box = document.getElementById('authSuccess');
    if (!box) return;
    box.style.display = 'none';
    box.textContent = '';
}

function readSignupState() {
    try {
        var raw = sessionStorage.getItem(signupStateKey);
        if (!raw) return {};
        return JSON.parse(raw);
    } catch (e) {
        return {};
    }
}

function writeSignupState(state) {
    sessionStorage.setItem(signupStateKey, JSON.stringify(state || {}));
}

function clearSignupState() {
    sessionStorage.removeItem(signupStateKey);
}

async function apiGet(path) {
    var res = await fetch(apiBase + path);
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok || !data.ok) {
        throw new Error((data && data.error) || 'Request failed');
    }
    return data;
}

async function apiPost(path, payload) {
    var res = await fetch(apiBase + path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload || {})
    });
    var data = await res.json().catch(function () { return {}; });
    if (!res.ok || !data.ok) {
        throw new Error((data && data.error) || 'Request failed');
    }
    return data;
}

function initAudioContext() {
    try {
        if (!audioContext) {
            audioContext = new (window.AudioContext || window.webkitAudioContext)();
        }
        if (audioContext.state === 'suspended') {
            audioContext.resume();
        }
    } catch (e) {}
    return audioContext;
}

function playGlassSound() {
    // Disabled globally: remove glass/click SFX from auth flows as well.
    return;
}

function bindGlobalButtonSounds() {
    document.addEventListener('click', function () {
        // Intentionally no click sound.
    }, true);
}

async function ensureNotAlreadyLoggedIn() {
    try {
        var payload = await apiGet('/api/auth/session');
        if (payload && payload.data && payload.data.logged_in) {
            window.location.href = 'index.html';
            return true;
        }
    } catch (e) {}
    return false;
}

function initLoginPage() {
    var signInBtn = document.getElementById('goSignIn');
    if (signInBtn) {
        signInBtn.addEventListener('click', function () {
            window.location.href = 'signin.html';
        });
    }

    var signUpBtn = document.getElementById('goSignUp');
    if (signUpBtn) {
        signUpBtn.addEventListener('click', function () {
            clearSignupState();
            window.location.href = 'signup-step1.html';
        });
    }
}

function initSignupStep1() {
    var form = document.getElementById('signupStep1Form');
    if (!form) return;

    var nameInput = document.getElementById('fullName');
    var existing = readSignupState();
    if (existing.name && nameInput) nameInput.value = existing.name;

    form.addEventListener('submit', function (e) {
        e.preventDefault();
        clearError();

        var name = (nameInput.value || '').trim();
        if (!name) {
            showError('Please enter your name.');
            return;
        }

        existing.name = name;
        writeSignupState(existing);
        window.location.href = 'signup-step2.html';
    });
}

function validateStrongPassword(password) {
    if (!password || password.length < 8) return 'Password must be at least 8 characters.';
    if (!/[A-Z]/.test(password)) return 'Password must include at least one uppercase letter.';
    if (!/[a-z]/.test(password)) return 'Password must include at least one lowercase letter.';
    if (!/[0-9]/.test(password)) return 'Password must include at least one number.';
    if (!/[^A-Za-z0-9]/.test(password)) return 'Password must include at least one special character.';
    return '';
}

function validateUsername(username) {
    if (!username) return 'Please enter your Aiba username.';
    if (username.length < 3 || username.length > 30) return 'Username must be between 3 and 30 characters.';
    if (!/^[a-zA-Z0-9._-]+$/.test(username)) {
        return 'Username can only use letters, numbers, dot, underscore, and hyphen.';
    }
    return '';
}

function initSignupStep2() {
    var state = readSignupState();
    if (!state.name) {
        window.location.href = 'signup-step1.html';
        return;
    }

    var form = document.getElementById('signupStep2Form');
    if (!form) return;

    var usernameInput = document.getElementById('username');
    var passwordInput = document.getElementById('password');
    var confirmInput = document.getElementById('confirmPassword');

    if (state.username && usernameInput) usernameInput.value = state.username;

    form.addEventListener('submit', function (e) {
        e.preventDefault();
        clearError();

        var username = (usernameInput.value || '').trim().toLowerCase();
        var password = passwordInput.value || '';
        var confirm = confirmInput.value || '';

        var usernameError = validateUsername(username);
        if (usernameError) {
            showError(usernameError);
            return;
        }

        var passwordError = validateStrongPassword(password);
        if (passwordError) {
            showError(passwordError);
            return;
        }

        if (password !== confirm) {
            showError('Password and confirmation do not match.');
            return;
        }

        state.username = username;
        state.password = password;
        writeSignupState(state);
        window.location.href = 'signup-step3.html';
    });
}

function initSignupStep3() {
    var state = readSignupState();
    if (!state.name || !state.username || !state.password) {
        window.location.href = 'signup-step1.html';
        return;
    }

    var selectedPurpose = state.purpose || '';
    var cards = Array.prototype.slice.call(document.querySelectorAll('.option-card'));
    var finishBtn = document.getElementById('finishSignup');

    function refreshSelection() {
        cards.forEach(function (card) {
            var val = card.getAttribute('data-value');
            card.classList.toggle('active', val === selectedPurpose);
        });
    }

    cards.forEach(function (card) {
        card.addEventListener('click', function () {
            selectedPurpose = card.getAttribute('data-value') || '';
            refreshSelection();
        });
    });

    refreshSelection();

    if (finishBtn) {
        finishBtn.addEventListener('click', async function () {
            clearError();
            clearSuccess();

            if (!selectedPurpose) {
                showError('Please choose what you will use Aiba for.');
                return;
            }

            state.purpose = selectedPurpose;
            writeSignupState(state);
            finishBtn.disabled = true;
            finishBtn.textContent = 'Creating Account...';

            try {
                await apiPost('/api/auth/signup', {
                    name: state.name,
                    username: state.username,
                    password: state.password,
                    purpose: state.purpose
                });
                clearSignupState();
                showSuccess('Account created successfully. Redirecting...');
                setTimeout(function () {
                    window.location.href = 'index.html';
                }, 600);
            } catch (e) {
                showError(e.message || 'Sign up failed.');
            } finally {
                finishBtn.disabled = false;
                finishBtn.textContent = 'Complete Sign Up';
            }
        });
    }
}

function formatHistoryDate(value) {
    if (!value) return '-';
    try {
        return new Date(value).toLocaleString();
    } catch (e) {
        return String(value);
    }
}

function renderSigninHistory(entries) {
    var listBox = document.getElementById('signinHistoryList');
    var emptyBox = document.getElementById('signinHistoryEmpty');
    if (!listBox || !emptyBox) return;

    listBox.innerHTML = '';
    var rows = Array.isArray(entries) ? entries : [];
    if (!rows.length) {
        emptyBox.style.display = 'block';
        return;
    }

    emptyBox.style.display = 'none';
    rows.forEach(function (row) {
        var item = document.createElement('div');
        item.className = 'signin-history-item';

        var username = String((row && row.username) || '-');
        var passwordMask = String((row && row.password_mask) || '********');
        var action = String((row && row.action) || 'signin');
        var status = String((row && row.status) || 'success');
        var ts = formatHistoryDate(row && row.timestamp);

        item.innerHTML =
            '<div><strong>Username:</strong> ' + username + '</div>' +
            '<div><strong>Password:</strong> ' + passwordMask + '</div>' +
            '<div class="signin-history-meta">' + action + ' | ' + status + ' | ' + ts + '</div>';

        listBox.appendChild(item);
    });
}

async function loadSigninHistory() {
    try {
        var payload = await apiGet('/api/auth/history?limit=12');
        var entries = (payload && payload.data && payload.data.entries) ? payload.data.entries : [];
        renderSigninHistory(entries);
    } catch (e) {
        renderSigninHistory([]);
    }
}

function initSignInPage() {
    var form = document.getElementById('signinForm');
    var usernameInput = document.getElementById('signinUsername');
    var passInput = document.getElementById('signinPassword');

    loadSigninHistory();

    if (form) {
        form.addEventListener('submit', async function (e) {
            e.preventDefault();
            clearError();
            clearSuccess();

            var username = (usernameInput.value || '').trim();
            var password = passInput.value || '';
            if (!username || !password) {
                showError('Please enter username and password.');
                return;
            }

            try {
                await apiPost('/api/auth/signin', {
                    username: username,
                    password: password
                });
                showSuccess('Signed in successfully. Redirecting...');
                await loadSigninHistory();
                setTimeout(function () {
                    window.location.href = 'index.html';
                }, 450);
            } catch (e2) {
                showError(e2.message || 'Sign in failed.');
                await loadSigninHistory();
            }
        });
    }
}

document.addEventListener('DOMContentLoaded', async function () {
    bindGlobalButtonSounds();
    var page = getPageId();
    if (await ensureNotAlreadyLoggedIn()) return;

    if (page === 'login') initLoginPage();
    if (page === 'signup-step1') initSignupStep1();
    if (page === 'signup-step2') initSignupStep2();
    if (page === 'signup-step3') initSignupStep3();
    if (page === 'signin') initSignInPage();
});
