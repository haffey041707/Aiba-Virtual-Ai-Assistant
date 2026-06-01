var siriWaveVisible = false;
var isRecording = false;
var isSpeaking = false;
var isListeningMode = false;
var isRequestInFlight = false;
var requestStartedAt = 0;
var speakingStartedAt = 0;
var speechWatchdogTimer = null;
var recognition = null;
var synthesis = window.speechSynthesis;
var audioContext = null;
var selectedVoice = null;
var isVoicePage = false;

var apiBase = 'http://127.0.0.1:5200';
var apiPortCandidates = [5200, 5201, 5202, 5203, 5204, 5205];
var apiDiscoveryInFlight = null;
var apiOfflinePromptedAt = 0;
var speechSettings = {
    rate: 0.96,
    pitch: 1.0,
    volume: 1.0
};
var speechLanguagePreference = 'en';
var recognitionLanguagePreference = 'en-us';
var autoLanguageDetection = false;
var availableVoices = [];
var remoteTtsAudio = null;
var remoteTtsSourceNode = null;
var remoteTtsGainNode = null;
var localBridgeAssumedPlaybackUntil = 0;

var lastUserInteractionTs = Date.now();
var lastProactiveTs = 0;
var idleSilenceMs = 60000;
var proactiveCooldownMs = 120000;
var enableIdleProactivePrompts = false;
var openingSilenceFollowupMs = 300000;
var openingSilenceFollowupArmed = false;
var openingSilenceFollowupArmedAt = 0;
var inlinePromptHideTimer = null;
var proactiveFallbackIndex = 0;
var proactiveFallbackPrompts = [
    'Are you there?',
    'Still with me?',
    'Want me to help with anything else?',
    'I am here whenever you are ready.'
];
var lastTranscriptProcessed = '';
var lastTranscriptSignature = '';
var lastTranscriptProcessedAt = 0;
var transcriptDedupMs = 3200;
var lastRecognitionEventSignature = '';
var lastRecognitionEventAt = 0;
var responseRequestTimeoutMs = 35000;
var voiceResponseRequestTimeoutMs = 15000;
var apiFetchTimeoutMs = 8000;
var fixedPakistaniServerVoice = 'en-IN-NeerjaNeural';
var fixedPakistaniUrduServerVoice = 'ur-PK-UzmaNeural';
var strictSingleSouthAsianGirlVoice = true;
var preferBrowserSpeechFirst = false;
var preferLocalSpeechBridge = true;
var preferDirectEelSpeechBridge = false;
var browserPlaybackNeedsUserGesture = false;
var fixedPakistaniVoiceLockKey = 'aiba_fixed_pakistani_voice_v6';
var fixedPakistaniVoiceRecord = null;
var wakeWordEnabled = false;
var wakeWordPhrase = 'hey aiba';
var wakeWordAcknowledgedAt = 0;
var lastWakeGreetingAt = 0;
var mainHandsFreeBooted = false;
var defaultWakeUpPhrase = 'aiba wake up';
var keepConversationAliveUntilClosed = true;
// Wake behavior: welcome user back when they say only wake phrase.
var speakWakeGreetingEnabled = true;
// Prevent Aiba from hearing and processing her own speaker output.
var ignoreTranscriptsUntil = 0;
var lastAssistantSpeechSignature = '';
var lastAssistantSpeechFinishedAt = 0;
var lastAssistantSpeechLangRoot = 'en';
var lastAssistantWasLanguageSwitch = false;
var speakingVisualSyncTimer = null;
var currentResponseSunState = '';
var speakLanguageSwitchAck = false;
var recognitionKeepAliveTimer = null;
var lastRecognitionLifecycleAt = 0;
var micPrimeInFlight = null;
var micPrimedAt = 0;
var micPrimeHooksAttached = false;
var lastMainAutoListenAttemptAt = 0;
var mainAutoMicBootAttempted = false;
var mainAutoMicRequestDone = false;
var mainAutoMicSettingsOpened = false;
var micStartFallbackTimer = null;
var recognitionStartErrorCount = 0;
var recognitionStartErrorAt = 0;
var micBlockedCooldownUntil = 0;
var micUnlockRetryArmed = false;
var pendingVoiceStartChime = false;
var ttsWarmupAttempted = false;
var requestSerialCounter = 0;
var recentVoiceCommandSignature = '';
var recentVoiceCommandAt = 0;
var recentSpokenResponseSignature = '';
var recentSpokenResponseAt = 0;
var recentSpokenResponseCommandSignature = '';
var recentHandledVoiceCommands = [];
var recentHandledVoiceCommandWindowMs = 9000;
var lastCompletedVoiceCommandSignature = '';
var lastCompletedVoiceCommandAt = 0;
var voiceCommandInProgressSignature = '';
var voiceCommandInProgressAt = 0;
var lastAcceptedVoiceResultSignature = '';
var lastAcceptedVoiceResultAt = 0;
var isLanguageSwitching = false;
var resumeListeningAfterLanguageSwitch = false;
var languageSwitchMuteUntil = 0;
var soundEffectsEnabled = false;
var notificationAlertsEnabled = true;
var memoryModeEnabled = true;
var responseLengthMode = 'balanced';
var uiSettingsStorageKey = 'aiba_ui_settings_v5';
var uiSettingsState = null;
var settingsControlsInitialized = false;
var voiceSettingsSaveTimer = null;
var voiceOwnerLockKey = 'aiba_voice_owner_lock_v1';
var voiceOwnerLockTtlMs = 7000;
var voiceOwnerHeartbeatTimer = null;
var voiceInstanceId = 'aiba-' + Math.random().toString(36).slice(2) + '-' + Date.now().toString(36);
var femaleVoiceHints = [
    'female',
    'woman',
    'girl',
    'neerja',
    'jenny',
    'aria',
    'ava',
    'sara',
    'heera',
    'hira',
    'natasha',
    'mehwish',
    'ayesha',
    'alina',
    'zara',
    'sana',
    'fatima',
    'lekha',
    'piya',
    'geeta',
    'vani',
    'soumya',
    'tara',
    'swara',
    'meera',
    'gul',
    'thilini',
    'amira',
    'samantha',
    'flo',
    'karen',
    'tessa',
    'moira'
];
var maleVoiceHints = [
    'male',
    'man',
    'boy',
    'asad',
    'aman',
    'rishi',
    'ryan',
    'david',
    'guy',
    'daniel',
    'thomas',
    'alex',
    'james',
    'john',
    'michael',
    'christopher',
    'eric',
    'adam',
    'liam',
    'andrew',
    'matthew'
];

function normalizeLangCode(code) {
    return String(code || '').trim().toLowerCase().replace('_', '-');
}

function readVoiceOwnerLock() {
    try {
        var raw = localStorage.getItem(voiceOwnerLockKey);
        if (!raw) return null;
        var parsed = JSON.parse(raw);
        if (!parsed || typeof parsed !== 'object') return null;
        var id = String(parsed.id || '').trim();
        var ts = Number(parsed.ts || 0);
        if (!id || !Number.isFinite(ts) || ts <= 0) return null;
        return { id: id, ts: ts };
    } catch (e) {
        return null;
    }
}

function writeVoiceOwnerLock(ts) {
    var nowTs = Number(ts) || Date.now();
    try {
        localStorage.setItem(
            voiceOwnerLockKey,
            JSON.stringify({
                id: voiceInstanceId,
                ts: nowTs
            })
        );
        return true;
    } catch (e) {
        return false;
    }
}

function isVoiceOwnerLockActive(lockRecord, nowTs) {
    if (!lockRecord || !lockRecord.id || !lockRecord.ts) return false;
    var now = Number(nowTs) || Date.now();
    return (now - Number(lockRecord.ts || 0)) <= voiceOwnerLockTtlMs;
}

function isCurrentVoiceOwner() {
    var now = Date.now();
    var lock = readVoiceOwnerLock();
    if (!isVoiceOwnerLockActive(lock, now)) return false;
    return lock.id === voiceInstanceId;
}

function tryClaimVoiceOwnerLock() {
    var now = Date.now();
    var lock = readVoiceOwnerLock();
    if (isVoiceOwnerLockActive(lock, now) && lock.id !== voiceInstanceId) {
        return false;
    }
    return writeVoiceOwnerLock(now);
}

function forceClaimVoiceOwnerLock() {
    return writeVoiceOwnerLock(Date.now());
}

function releaseVoiceOwnerLock() {
    var lock = readVoiceOwnerLock();
    if (!lock || lock.id !== voiceInstanceId) return;
    try {
        localStorage.removeItem(voiceOwnerLockKey);
    } catch (e) {}
}

function startVoiceOwnerHeartbeat() {
    if (voiceOwnerHeartbeatTimer) return;
    voiceOwnerHeartbeatTimer = setInterval(function () {
        if (!isListeningMode) return;
        if (!isCurrentVoiceOwner()) {
            // Focused/active window should be able to reclaim voice ownership
            // so user speech is not silently ignored.
            var canForceTakeover = false;
            try {
                canForceTakeover = !document.hidden || (typeof document.hasFocus === 'function' && document.hasFocus());
            } catch (e) {
                canForceTakeover = false;
            }
            if (canForceTakeover && forceClaimVoiceOwnerLock()) {
                logRealtime('Recovered voice owner lock for active window.');
                return;
            }
            if (!tryClaimVoiceOwnerLock()) {
                logRealtime('Voice lock moved to another window. Stopping local mic.');
                stopListeningMode();
                updateSiriStatusText('Voice active in another window');
                showInlinePrompt('Voice is active in another Aiba window.', 1500);
                return;
            }
        } else {
            writeVoiceOwnerLock(Date.now());
        }
    }, 1200);
}

function stopVoiceOwnerHeartbeat() {
    if (!voiceOwnerHeartbeatTimer) return;
    clearInterval(voiceOwnerHeartbeatTimer);
    voiceOwnerHeartbeatTimer = null;
}

function handleVoiceOwnerStorageChange(event) {
    if (!event || event.key !== voiceOwnerLockKey) return;
    if (!isListeningMode) return;
    if (isCurrentVoiceOwner()) return;
    var canForceTakeover = false;
    try {
        canForceTakeover = !document.hidden || (typeof document.hasFocus === 'function' && document.hasFocus());
    } catch (e) {
        canForceTakeover = false;
    }
    if (canForceTakeover && forceClaimVoiceOwnerLock()) {
        logRealtime('Recovered voice lock after storage ownership change.');
        return;
    }
    var lock = readVoiceOwnerLock();
    if (isVoiceOwnerLockActive(lock, Date.now())) {
        logRealtime('Detected another active voice window. Stopping local mic.');
        stopListeningMode();
        updateSiriStatusText('Voice active in another window');
    }
}

function normalizeWakeWordText(value) {
    var text = String(value || '').toLowerCase();
    text = text.replace(/[^a-z0-9\s]/g, ' ');
    text = text.replace(/\s+/g, ' ').trim();
    return text;
}

function isUrduWakePhraseText(text) {
    var value = String(text || '').trim();
    if (!value) return false;
    return (
        /(?:آئیبا|عائبہ)\s*(?:جاگو|جاگ\s*جاؤ|اٹھو)/i.test(value) ||
        /\baiba\s*(?:jaago|jago|jaag|utho)\b/i.test(value) ||
        /\b(?:jaago|jago|jaag|utho)\s*aiba\b/i.test(value)
    );
}

function isLanguageSwitchCommandText(text) {
    var raw = String(text || '').trim();
    var value = raw.toLowerCase();
    if (!value) return false;
    if (/(?:speak|talk|respond|reply)\s+(?:in|using)\s+(english|urdu|urudu|urdo|urdoo)\b/.test(value)) return true;
    if (/(?:speak|talk|respond|reply)\s+(english|urdu|urudu|urdo|urdoo)\b/.test(value)) return true;
    if (/(?:change|switch)\s+(?:the\s+)?(?:voice|speech)?\s*(?:language)?\s*(?:to)?\s+(english|urdu|urudu|urdo|urdoo)\b/.test(value)) return true;
    if (/^\s*(?:english|urdu|urudu|urdo|urdoo)\s*(?:language|mode|voice)?\s*$/i.test(raw)) return true;
    if (/\b(?:english|urdu|urudu|urdo|urdoo)\s+bolo\b/.test(value)) return true;
    if (/(?:voice|speech)\s+language\b/.test(value)) return true;
    if (/\b(auto language|auto detect language|language switch)\b/.test(value)) return true;
    if (/(?:زبان|لینگویج)\s*(?:بدل|تبدیل|switch|change)/i.test(raw)) return true;
    if (/(?:اردو|انگریزی)\s*(?:میں|me)?\s*(?:بات|بول|کہو|کریں|کرو|کر)\b/i.test(raw)) return true;
    if (/(?:اردو|انگریزی)\s*(?:زبان|موڈ|وائس)?\s*(?:پر|میں)?\s*(?:چینج|سوئچ|تبدیل|بدل)/i.test(raw)) return true;
    return false;
}

function resolveRequestedSpeechLanguage(text) {
    var raw = String(text || '').trim();
    var value = raw.toLowerCase();
    if (!raw) return '';
    if (/(?:\burdu\b|\burudu\b|\burdo\b|\burdoo\b|اردو)/i.test(raw)) return 'ur';
    if (/(?:\benglish\b|انگریزی)/i.test(raw)) return 'en';
    if (!isLanguageSwitchCommandText(raw)) return '';
    return normalizeUiSpeechLanguage(speechLanguagePreference) === 'ur' ? 'en' : 'ur';
}

function buildLanguageSwitchAckText(targetLang, unchanged) {
    var lang = normalizeUiSpeechLanguage(targetLang);
    if (lang === 'ur') {
        return unchanged
            ? 'اردو پہلے سے فعال ہے۔'
            : 'ٹھیک ہے، اب میں اردو میں بات کروں گی۔';
    }
    return unchanged
        ? 'English is already active.'
        : 'Sure, I will speak in English now.';
}

function resolveWakeWordCommand(transcript) {
    var original = String(transcript || '').trim();

    // Prioritize explicit "Aiba wake up" phrase regardless of configured wake alias.
    var explicitWakeMatch = original.match(/\b(?:hey\s+)?aiba\s+wake\s*up\b|\bwake\s*up\s+(?:hey\s+)?aiba\b/i);
    if (explicitWakeMatch) {
        var explicitStart = explicitWakeMatch.index || 0;
        var explicitEnd = explicitStart + String(explicitWakeMatch[0] || '').length;
        var explicitTrimmed = (original.slice(0, explicitStart) + ' ' + original.slice(explicitEnd)).trim();
        explicitTrimmed = explicitTrimmed.replace(/^[,.:;!?-]+\s*/, '').replace(/\s+/g, ' ').trim();
        return {
            accepted: true,
            command: explicitTrimmed,
            wakeOnly: !explicitTrimmed,
            woke: true,
            matchedAlias: 'aiba wake up'
        };
    }

    var explicitUrduWakeMatch = original.match(
        /(?:آئیبا|عائبہ)\s*(?:جاگو|جاگ\s*جاؤ|اٹھو)|\baiba\s*(?:jaago|jago|jaag|utho)\b|\b(?:jaago|jago|jaag|utho)\s*aiba\b/i
    );
    if (explicitUrduWakeMatch) {
        var urduStart = explicitUrduWakeMatch.index || 0;
        var urduEnd = urduStart + String(explicitUrduWakeMatch[0] || '').length;
        var urduTrimmed = (original.slice(0, urduStart) + ' ' + original.slice(urduEnd)).trim();
        urduTrimmed = urduTrimmed.replace(/^[,.:;!?-]+\s*/, '').replace(/\s+/g, ' ').trim();
        return {
            accepted: true,
            command: urduTrimmed,
            wakeOnly: !urduTrimmed,
            woke: true,
            matchedAlias: 'aiba-jago'
        };
    }

    if (!wakeWordEnabled) {
        return { accepted: true, command: original, wakeOnly: false, woke: false };
    }

    var normalizedWake = normalizeWakeWordText(wakeWordPhrase || 'hey aiba') || 'hey aiba';
    var normalizedSpeech = normalizeWakeWordText(original);
    var aliases = [normalizedWake, 'aiba wake up', 'aiba wakeup', 'hey aiba wake up', 'hey aiba', 'hey bia'];
    var matchedAlias = '';

    for (var i = 0; i < aliases.length; i++) {
        var alias = aliases[i];
        if (!alias) continue;
        if (
            normalizedSpeech === alias ||
            normalizedSpeech.indexOf(alias + ' ') === 0 ||
            normalizedSpeech.indexOf(' ' + alias + ' ') !== -1
        ) {
            matchedAlias = alias;
            break;
        }
    }

    if (!matchedAlias) {
        var nowTs = Date.now();
        // Dedicated voice page should accept direct commands once listening is active.
        if (isVoicePage && isListeningMode) {
            return { accepted: true, command: original, wakeOnly: false, woke: false };
        }
        // Session mode: once wake mode is active, keep accepting natural follow-ups
        // until user stops/closes listening mode.
        if (keepConversationAliveUntilClosed && isListeningMode && wakeWordAcknowledgedAt > 0) {
            return { accepted: true, command: original, wakeOnly: false, woke: false };
        }
        // Fallback window for non-session mode behavior.
        if (wakeWordAcknowledgedAt > 0 && (nowTs - wakeWordAcknowledgedAt) <= 45000) {
            return { accepted: true, command: original, wakeOnly: false, woke: false };
        }
        return { accepted: false, command: '', wakeOnly: false, woke: false };
    }

    var wakeRegex = new RegExp('\\b' + matchedAlias.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b', 'i');
    var trimmed = original.replace(wakeRegex, '').trim();
    trimmed = trimmed.replace(/^[,.:;!?-]+\s*/, '').trim();
    return {
        accepted: true,
        command: trimmed,
        wakeOnly: !trimmed,
        woke: true,
        matchedAlias: matchedAlias
    };
}

function toSpeechLangCode(code) {
    var normalized = normalizeLangCode(code);
    if (!normalized || normalized === 'auto') return 'en-US';

    var map = {
        'zh': 'zh-CN',
        'zh-cn': 'zh-CN',
        'zh-tw': 'zh-TW',
        'pt': 'pt-PT',
        'en': 'en-PK',
        'ur': 'ur-PK',
        'hi': 'hi-IN',
        'ar': 'ar-SA',
        'fa': 'fa-IR',
        'tr': 'tr-TR',
        'ru': 'ru-RU',
        'fr': 'fr-FR',
        'de': 'de-DE',
        'es': 'es-ES',
        'it': 'it-IT',
        'ja': 'ja-JP',
        'ko': 'ko-KR',
        'bn': 'bn-BD',
        'ta': 'ta-IN',
        'te': 'te-IN',
        'si': 'si-LK',
        'th': 'th-TH',
        'id': 'id-ID',
        'ms': 'ms-MY',
        'nl': 'nl-NL',
        'sv': 'sv-SE',
        'pl': 'pl-PL',
        'uk': 'uk-UA',
        'vi': 'vi-VN'
    };

    if (map[normalized]) return map[normalized];
    if (/^[a-z]{2}-[a-z]{2}$/.test(normalized)) {
        var parts = normalized.split('-');
        return parts[0] + '-' + parts[1].toUpperCase();
    }
    if (/^[a-z]{2}$/.test(normalized)) {
        return normalized + '-' + normalized.toUpperCase();
    }
    return 'en-US';
}

function getLangRoot(code) {
    return normalizeLangCode(code).split('-')[0];
}

function detectLanguageFromText(text) {
    var value = String(text || '');
    if (!value.trim()) return null;
    if (/[\u0600-\u06FF]/.test(value)) return 'ur-PK';
    if (/[\u0900-\u097F]/.test(value)) return 'hi-IN';
    if (/[\u0980-\u09FF]/.test(value)) return 'bn-BD';
    if (/[\u0B80-\u0BFF]/.test(value)) return 'ta-IN';
    if (/[\u0C00-\u0C7F]/.test(value)) return 'te-IN';
    if (/[\u0D80-\u0DFF]/.test(value)) return 'si-LK';
    if (/[\u4E00-\u9FFF]/.test(value)) return 'zh-CN';
    if (/[\u3040-\u30FF]/.test(value)) return 'ja-JP';
    if (/[\uAC00-\uD7AF]/.test(value)) return 'ko-KR';
    if (/[\u0400-\u04FF]/.test(value)) return 'ru-RU';
    if (/[\u0370-\u03FF]/.test(value)) return 'el-GR';
    if (/[\u0590-\u05FF]/.test(value)) return 'he-IL';
    if (/[\u0E00-\u0E7F]/.test(value)) return 'th-TH';
    return null;
}

function looksLikeRomanUrduText(text) {
    var value = String(text || '').toLowerCase();
    if (!value.trim()) return false;
    if (/[\u0600-\u06FF]/.test(value)) return true;

    var compact = value.replace(/[^a-z0-9\s]/g, ' ').replace(/\s+/g, ' ').trim();
    if (!compact) return false;

    var hints = [
        'kya', 'kaisa', 'kaisi', 'kaise', 'mujhe', 'mujhy', 'mera', 'meri', 'mere',
        'apka', 'aap', 'tum', 'haan', 'han', 'nahi', 'nahin', 'nhi', 'theek', 'thik',
        'acha', 'accha', 'shukriya', 'mausam', 'mosam', 'barish', 'garmi', 'sardi',
        'urdu', 'allah', 'assalamualaikum', 'walaikum'
    ];
    var score = 0;
    for (var i = 0; i < hints.length; i++) {
        var hint = hints[i];
        if (new RegExp('(^|\\s)' + hint + '(\\s|$)').test(compact)) {
            score += 1;
            if (score >= 2) return true;
        }
    }

    if (/\b(mausam|mosam|barish|garmi|sardi)\b/.test(compact)) return true;
    return false;
}

function isUrduLikeText(text) {
    return /[\u0600-\u06FF]/.test(String(text || '')) || looksLikeRomanUrduText(text);
}

function hasUrduScriptText(text) {
    return /[\u0600-\u06FF]/.test(String(text || ''));
}

function looksMostlyLatinText(text) {
    var value = String(text || '');
    if (!value.trim()) return false;
    var latinChars = value.match(/[A-Za-z]/g) || [];
    if (!latinChars.length) return false;
    var urduChars = value.match(/[\u0600-\u06FF]/g) || [];
    return latinChars.length >= 4 && latinChars.length >= (urduChars.length * 2);
}

function shouldPreferUrduSpeechForTurn(responseText, userText) {
    var response = String(responseText || '').trim();
    if (!response) return isUrduLikeText(userText);
    if (hasUrduScriptText(response)) return true;
    if (looksLikeRomanUrduText(response) && isUrduLikeText(userText)) return true;
    if (isUrduLikeText(userText) && !looksMostlyLatinText(response)) return true;
    return false;
}

function resolveSpeechLangForText(text) {
    var explicit = normalizeLangCode(speechLanguagePreference);
    if (explicit && explicit !== 'auto') {
        return toSpeechLangCode(explicit);
    }
    if (!autoLanguageDetection) {
        var uiPinned = normalizeUiSpeechLanguage((uiSettingsState && uiSettingsState.language) || 'en');
        return uiPinned === 'ur' ? 'ur-PK' : 'en-US';
    }
    var scriptDetected = detectLanguageFromText(text);
    if (scriptDetected && getLangRoot(scriptDetected) === 'ur') {
        return 'ur-PK';
    }
    if (looksLikeRomanUrduText(text)) {
        return 'ur-PK';
    }
    if (autoLanguageDetection) {
        var detected = detectLanguageFromText(text);
        if (detected) return detected;
    }
    return getPreferredSpeechLang();
}

function shouldForceEnglishSpeech(text) {
    var value = String(text || '').trim();
    if (!value) return false;
    var explicit = normalizeLangCode(speechLanguagePreference);
    if (getLangRoot(explicit) === 'ur') return false;
    if (isUrduLikeText(value)) return false;
    return (
        /^current weather in\b/i.test(value) ||
        /^weather in\b/i.test(value) ||
        /^forecast for\b/i.test(value) ||
        /^temperature in\b/i.test(value)
    );
}

function resolveSpeechLangForTurn(responseText, userText) {
    var explicit = normalizeLangCode(speechLanguagePreference);
    var prefersUrduTurn = shouldPreferUrduSpeechForTurn(responseText, userText);
    if (explicit && explicit !== 'auto') {
        var explicitRoot = getLangRoot(explicit);
        if (explicitRoot === 'en' && prefersUrduTurn) {
            return 'ur-PK';
        }
        if (
            explicitRoot === 'ur' &&
            !prefersUrduTurn &&
            looksMostlyLatinText(responseText) &&
            !isUrduLikeText(userText)
        ) {
            return 'en-PK';
        }
        return toSpeechLangCode(explicit);
    }
    if (!autoLanguageDetection) {
        var uiPinned = normalizeUiSpeechLanguage((uiSettingsState && uiSettingsState.language) || 'en');
        return uiPinned === 'ur' ? 'ur-PK' : 'en-US';
    }
    if (prefersUrduTurn || isUrduLikeText(userText)) {
        return 'ur-PK';
    }
    if (shouldForceEnglishSpeech(responseText)) {
        return 'en-US';
    }
    return resolveSpeechLangForText(responseText);
}

function voiceNameHasAnyHint(nameLower, hints) {
    if (!nameLower || !hints || !hints.length) return false;
    var tokenized = ' ' + nameLower.replace(/[^a-z0-9]+/g, ' ') + ' ';
    for (var i = 0; i < hints.length; i++) {
        var hint = String(hints[i] || '').toLowerCase();
        if (!hint) continue;
        if (hint === 'male' || hint === 'man' || hint === 'boy') {
            if (tokenized.indexOf(' ' + hint + ' ') !== -1) return true;
        } else if (nameLower.indexOf(hint) !== -1) {
            return true;
        }
    }
    return false;
}

function isLikelyFemaleVoice(voice) {
    if (!voice) return false;
    var name = String(voice.name || '').toLowerCase();
    return voiceNameHasAnyHint(name, femaleVoiceHints);
}

function isLikelyMaleVoice(voice) {
    if (!voice) return false;
    var name = String(voice.name || '').toLowerCase();
    if (!name) return false;
    var tokenized = ' ' + name.replace(/[^a-z0-9]+/g, ' ') + ' ';
    for (var i = 0; i < maleVoiceHints.length; i++) {
        var hint = String(maleVoiceHints[i] || '').toLowerCase();
        if (!hint) continue;
        if (hint === 'male' || hint === 'man' || hint === 'boy') {
            if (tokenized.indexOf(' ' + hint + ' ') !== -1) return true;
            continue;
        }
        if (tokenized.indexOf(' ' + hint + ' ') !== -1) return true;
        if (name.indexOf(hint + 'neural') !== -1) return true;
    }
    return false;
}

function isLikelyUrduVoiceName(voiceName) {
    var name = String(voiceName || '').toLowerCase().trim();
    if (!name) return false;
    return (
        name.indexOf('ur-') === 0 ||
        name.indexOf('uzma') !== -1 ||
        name.indexOf('gul') !== -1 ||
        name.indexOf('sana') !== -1 ||
        name.indexOf('urdu') !== -1 ||
        name.indexOf('pakistan') !== -1 ||
        name.indexOf('pakistani') !== -1
    );
}

function isSouthAsianVoiceLanguage(voice) {
    if (!voice) return false;
    var lang = normalizeLangCode(voice.lang || '');
    return lang === 'en-in' || lang === 'en-pk' || lang === 'ur-pk' || lang === 'ur-in' || lang === 'hi-in' || lang === 'si-lk';
}

function isPreferredSouthAsianFemaleVoice(voice) {
    if (!voice || isLikelyMaleVoice(voice)) return false;
    var name = String(voice.name || '').toLowerCase();
    if (
        name.indexOf('neerja') !== -1 ||
        name.indexOf('tara') !== -1 ||
        name.indexOf('lekha') !== -1 ||
        name.indexOf('piya') !== -1 ||
        name.indexOf('geeta') !== -1 ||
        name.indexOf('vani') !== -1 ||
        name.indexOf('soumya') !== -1 ||
        name.indexOf('swara') !== -1 ||
        name.indexOf('meera') !== -1 ||
        name.indexOf('gul') !== -1 ||
        name.indexOf('thilini') !== -1 ||
        name.indexOf('sana') !== -1 ||
        name.indexOf('heera') !== -1 ||
        name.indexOf('hira') !== -1 ||
        name.indexOf('pakistan') !== -1 ||
        name.indexOf('pakistani') !== -1 ||
        name.indexOf('india') !== -1 ||
        name.indexOf('indian') !== -1
    ) {
        return true;
    }
    return isSouthAsianVoiceLanguage(voice) && isLikelyFemaleVoice(voice);
}

function findVoiceForLanguage(langCode) {
    var voices = availableVoices.length ? availableVoices : synthesis.getVoices();
    if (!voices || !voices.length) return null;

    var target = normalizeLangCode(langCode);
    var targetRoot = getLangRoot(target);
    for (var i = 0; i < voices.length; i++) {
        var vExact = normalizeLangCode(voices[i].lang);
        if (vExact === target && isPreferredSouthAsianFemaleVoice(voices[i])) return voices[i];
    }
    for (var j = 0; j < voices.length; j++) {
        var vRoot = getLangRoot(voices[j].lang);
        if (vRoot === targetRoot && isPreferredSouthAsianFemaleVoice(voices[j])) return voices[j];
    }
    return null;
}

function findFirstAllowedVoice(voices) {
    if (!voices || !voices.length) return null;
    for (var i = 0; i < voices.length; i++) {
        if (isPreferredSouthAsianFemaleVoice(voices[i])) return voices[i];
    }
    return null;
}

function findAnyNonMaleVoice(voices) {
    if (!voices || !voices.length) return null;
    for (var i = 0; i < voices.length; i++) {
        if (!isLikelyMaleVoice(voices[i])) return voices[i];
    }
    return voices[0] || null;
}

function resolveRecognitionLanguage() {
    var explicit = normalizeLangCode(recognitionLanguagePreference);
    if (explicit && explicit !== 'auto') {
        return toSpeechLangCode(explicit);
    }
    return 'en-US';
}

function looksCodeHeavyForSpeech(text) {
    var raw = String(text || '');
    if (!raw.trim()) return false;
    if (/```[\s\S]*?```/.test(raw)) return true;

    var lines = raw.split(/\r?\n/).map(function (line) { return String(line || '').trim(); }).filter(Boolean);
    if (!lines.length) return false;

    var symbolCount = (raw.match(/[{}\[\]<>_=+*/\\|;`$]/g) || []).length;
    var alphaCount = (raw.match(/[A-Za-z\u0600-\u06FF]/g) || []).length;
    if (symbolCount >= 22 && symbolCount > alphaCount) return true;

    var codeLineHits = 0;
    var keywordRe = /\b(def|class|import|from|return|function|const|let|var|if|else|elif|for|while|try|except|catch|finally|public|private|static|void|new|switch|case|lambda|select|insert|update|delete)\b/i;
    var cmdRe = /^(?:pip|python|npm|node|git|curl|wget|brew|apt)\b/i;
    var fileRe = /(?:^|[\s"'])[\w./-]+\.(?:py|js|ts|tsx|jsx|json|yaml|yml|sh|md|html|css)\b/i;

    for (var i = 0; i < Math.min(lines.length, 30); i++) {
        var compact = lines[i];
        var hasCodePunct = /[{}\[\]();=<>]/.test(compact);
        var hasKeyword = keywordRe.test(compact);
        var looksCmd = cmdRe.test(compact);
        var looksPath = fileRe.test(compact);
        if ((hasCodePunct && hasKeyword) || looksCmd || looksPath) {
            codeLineHits += 1;
            if (codeLineHits >= 2) return true;
        }
    }

    var longSymbolSpans = (raw.match(/[{}\[\]<>_=+*/\\|;`$]{3,}/g) || []).length;
    if (longSymbolSpans >= 2) return true;
    return false;
}

function speechSafeCodeSummary(text) {
    if (isUrduLikeText(text)) {
        return 'میں نے جواب تیار کر دیا ہے۔ کوڈ اسکرین پر ہے، میں اسے آسان لفظوں میں سمجھا سکتی ہوں۔';
    }
    return 'I prepared the result. The code is on screen, and I can explain it simply.';
}

function sanitizeForSpeech(text) {
    var value = String(text || '');
    // Remove emoji ranges and forced "smile/smiling" wording to avoid spoken "smiling face" output.
    value = value.replace(/[\u{1F300}-\u{1FAFF}\u2600-\u27BF]/gu, '');
    value = value.replace(/\bsmil(?:e|es|ey|eys|ing)\b/gi, '');
    // Strip markdown/link/code artifacts that make speech unclear.
    value = value.replace(/```[\s\S]*?```/g, ' ');
    value = value.replace(/`([^`]+)`/g, '$1');
    value = value.replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/gi, '$1');
    value = value.replace(/https?:\/\/\S+/gi, ' ');
    value = value.replace(/\bwww\.[^\s]+/gi, ' ');
    value = value.replace(/<[^>]+>/g, ' ');
    value = value.replace(/[`*_#~]+/g, ' ');
    value = value.replace(/\s*\|\s*/g, ', ');
    // Keep fallback responses natural: strip cloud quota/status notices if present.
    var cloudNoticePatterns = [
        /^\s*gemini\b[^.!?\n]{0,240}\b(?:quota|rate\s*limit|resource[_\s-]*exhausted|api\s*key|permission|unauthenticated|forbidden)\b[^.!?\n]*[.!?]?\s*/i,
        /^\s*cloud(?:\s+ai)?\b[^.!?\n]{0,160}\b(?:quota|rate\s*limit)\b[^.!?\n]*[.!?]?\s*/i,
        /^\s*so\s+i\s+am\s+answering\s+in\s+local\s+mode\.?\s*/i
    ];
    for (var i = 0; i < cloudNoticePatterns.length; i++) {
        value = value.replace(cloudNoticePatterns[i], '');
    }
    value = value.replace(/\s{2,}/g, ' ').trim();
    return value;
}

function normalizeSentenceForDedup(value) {
    var text = String(value || '').toLowerCase();
    text = text.replace(/[^a-z0-9\u0600-\u06FF\s]/g, ' ');
    text = text.replace(/\s+/g, ' ').trim();
    return text;
}

function normalizeCapturedVoiceCommand(text) {
    var value = String(text || '').replace(/\s+/g, ' ').trim();
    if (!value) return '';
    var words = value.split(' ').filter(Boolean);
    if (words.length >= 4) {
        // Mobile Web Speech sometimes returns "phrase phrase" in one final result.
        for (var chunk = Math.floor(words.length / 2); chunk >= 2; chunk--) {
            var first = words.slice(0, chunk).join(' ');
            var second = words.slice(chunk, chunk * 2).join(' ');
            if (!second) continue;
            if (normalizeTranscriptForDedup(first) === normalizeTranscriptForDedup(second)) {
                var tail = words.slice(chunk * 2).join(' ');
                value = (first + (tail ? (' ' + tail) : '')).trim();
                words = value.split(' ').filter(Boolean);
                break;
            }
        }
    }
    // Collapse repeated single tokens ("yes yes yes" -> "yes").
    value = value.replace(/\b([a-zA-Z0-9\u0600-\u06FF]+)(?:\s+\1){1,}\b/gu, '$1');
    return value.replace(/\s{2,}/g, ' ').trim();
}

function collapseRepeatedSpeechPhrases(text) {
    var value = String(text || '').trim();
    if (!value) return value;

    var pieces = value.match(/[^.!?\n]+[.!?]?|\n+/g) || [value];
    var out = [];
    var recent = [];

    for (var i = 0; i < pieces.length; i++) {
        var piece = String(pieces[i] || '');
        if (!piece.trim()) continue;
        if (/^\n+$/.test(piece)) {
            if (out.length && !/^\n+$/.test(out[out.length - 1])) out.push('\n');
            continue;
        }
        var normalized = normalizeSentenceForDedup(piece);
        if (!normalized) continue;
        if (recent.indexOf(normalized) !== -1) continue;
        recent.push(normalized);
        if (recent.length > 6) recent.shift();
        out.push(piece.trim());
    }

    var cleaned = out.join(' ');
    cleaned = cleaned.replace(/\b([a-zA-Z]+)(\s+\1){2,}\b/gi, '$1');
    cleaned = cleaned.replace(/\s+([,.!?;:])/g, '$1');
    cleaned = cleaned.replace(/\s{2,}/g, ' ').trim();
    return cleaned;
}

function pruneRecentHandledVoiceCommands(nowTs) {
    var now = Number(nowTs) || Date.now();
    recentHandledVoiceCommands = recentHandledVoiceCommands.filter(function (entry) {
        if (!entry || !entry.sig) return false;
        return (now - Number(entry.at || 0)) <= recentHandledVoiceCommandWindowMs;
    });
}

function hasRecentlyHandledVoiceCommand(signature, nowTs) {
    var sig = String(signature || '').trim();
    if (!sig) return false;
    pruneRecentHandledVoiceCommands(nowTs);
    for (var i = 0; i < recentHandledVoiceCommands.length; i++) {
        if (recentHandledVoiceCommands[i].sig === sig) return true;
    }
    return false;
}

function rememberHandledVoiceCommand(signature, nowTs) {
    var sig = String(signature || '').trim();
    if (!sig) return;
    var now = Number(nowTs) || Date.now();
    pruneRecentHandledVoiceCommands(now);
    recentHandledVoiceCommands = recentHandledVoiceCommands.filter(function (entry) {
        return entry && entry.sig !== sig;
    });
    recentHandledVoiceCommands.push({ sig: sig, at: now });
}

function normalizeNaturalSpeechSettings() {
    if (!strictSingleSouthAsianGirlVoice) return;
    speechSettings.rate = Math.max(0.7, Math.min(1.3, Number(speechSettings.rate) || 1.0));
    speechSettings.pitch = Math.max(0.98, Math.min(1.04, Number(speechSettings.pitch) || 1.01));
    speechSettings.volume = Math.max(0.0, Math.min(1.0, Number(speechSettings.volume) || 1.0));
}

function normalizeTranscriptForDedup(text) {
    var value = String(text || '').toLowerCase();
    value = value.replace(/[^a-z0-9\u0600-\u06FF\s]/g, ' ');
    value = value.replace(/\s+/g, ' ').trim();
    return value;
}

function isMostlyNumericTranscript(text) {
    var value = String(text || '').trim();
    if (!value) return false;
    var normalized = value.replace(/[^\d\u0660-\u0669\u06F0-\u06F9\s.,-]/g, '').trim();
    if (!normalized) return false;
    var letterCount = (value.match(/[A-Za-z\u0600-\u06FF]/g) || []).length;
    var digitCount = (value.match(/[\d\u0660-\u0669\u06F0-\u06F9]/g) || []).length;
    if (digitCount === 0) return false;
    if (letterCount === 0 && digitCount >= 1) return true;
    return digitCount >= Math.max(3, letterCount * 2);
}

function shouldIgnoreLikelyAssistantEcho(commandText, nowTs) {
    var currentSig = normalizeTranscriptForDedup(commandText);
    if (!currentSig || !lastAssistantSpeechSignature) return false;
    var sinceAssistantMs = nowTs - lastAssistantSpeechFinishedAt;
    if (sinceAssistantMs > 30000) return false;
    if (currentSig === lastAssistantSpeechSignature) return true;
    if (
        sinceAssistantMs < 2500 &&
        currentSig.length >= 5 &&
        (
            lastAssistantSpeechSignature.indexOf(currentSig) !== -1 ||
            currentSig.indexOf(lastAssistantSpeechSignature) !== -1
        )
    ) {
        return true;
    }

    var nowTokens = currentSig.split(' ').filter(Boolean);
    var prevTokens = lastAssistantSpeechSignature.split(' ').filter(Boolean);
    if (!nowTokens.length || !prevTokens.length) return false;
    var prevSet = new Set(prevTokens);
    var overlap = 0;
    for (var i = 0; i < nowTokens.length; i++) {
        if (prevSet.has(nowTokens[i])) overlap += 1;
    }
    var minLen = Math.max(1, Math.min(nowTokens.length, prevTokens.length));
    var overlapRatio = overlap / minLen;
    if (
        sinceAssistantMs < 4500 &&
        overlap >= 2 &&
        overlapRatio >= 0.72 &&
        !isLanguageSwitchCommandText(commandText)
    ) {
        return true;
    }
    return overlap >= 3 && overlapRatio >= 0.82;
}

function isExplicitVoiceInterruptCommand(text) {
    var value = String(text || '').trim().toLowerCase();
    if (!value) return false;
    return /^(?:stop|cancel|quiet|mute|enough|bas|بس)(?:\s+(?:speaking|talking|voice|aiba|assistant))?$/.test(value) ||
        /\b(?:stop speaking|stop talking|be quiet|shut up|cancel reply|cancel response)\b/.test(value);
}

async function requestResponseWithTimeout(text, timeoutMs, requestMeta) {
    requestMeta = requestMeta || {};
    var minTimeout = requestMeta.voiceMode ? 4200 : 5000;
    var timeout = Math.max(minTimeout, Number(timeoutMs) || responseRequestTimeoutMs);
    var apiError = null;
    try {
        var res = await fetchApiWithTimeout(
            '/api/respond',
            {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    message: String(text || ''),
                    voice_mode: !!requestMeta.voiceMode
                })
            },
            timeout
        );
        if (!res.ok) {
            var detail = await res.text().catch(function () { return ''; });
            throw new Error('API respond failed (' + res.status + ')' + (detail ? ': ' + detail.slice(0, 140) : ''));
        }
        var payload = await res.json().catch(function () { return {}; });
        if (!payload || payload.ok === false) {
            throw new Error((payload && payload.error) || 'API respond returned invalid payload');
        }
        return String(payload.response || '').trim();
    } catch (apiErr) {
        apiError = apiErr;
        if (typeof logRealtime === 'function') {
            logRealtime('Primary API response path failed: ' + ((apiErr && apiErr.message) || apiErr));
        }
    }

    var bridgeAvailable = !!(window.eel && typeof eel.generate_response === 'function');
    if (bridgeAvailable) {
        var timer = null;
        try {
            var bridgeTimeout = Math.max(4000, Math.min(12000, timeout));
            var responsePromise = eel.generate_response(text, !!requestMeta.voiceMode)();
            var timeoutPromise = new Promise(function (_, reject) {
                timer = setTimeout(function () {
                    reject(new Error('Eel response timed out after ' + bridgeTimeout + 'ms'));
                }, bridgeTimeout);
            });
            var bridgeResponse = await Promise.race([responsePromise, timeoutPromise]);
            return String(bridgeResponse || '').trim();
        } catch (bridgeErr) {
            if (typeof logRealtime === 'function') {
                logRealtime('Eel response fallback failed: ' + ((bridgeErr && bridgeErr.message) || bridgeErr));
            }
        } finally {
            if (timer) clearTimeout(timer);
        }
    }

    if (apiError) throw apiError;
    throw new Error('Response generation path unavailable');
}

async function fetchWithTimeout(url, options, timeoutMs) {
    var timeout = Math.max(1000, Number(timeoutMs) || apiFetchTimeoutMs);
    if (typeof AbortController === 'function') {
        var controller = new AbortController();
        var timerId = setTimeout(function () {
            controller.abort();
        }, timeout);
        try {
            var opts = options ? Object.assign({}, options) : {};
            opts.signal = controller.signal;
            return await fetch(url, opts);
        } finally {
            clearTimeout(timerId);
        }
    }

    var timer = null;
    try {
        var fetchPromise = fetch(url, options || undefined);
        var timeoutPromise = new Promise(function (_, reject) {
            timer = setTimeout(function () {
                reject(new Error('Fetch timed out after ' + timeout + 'ms'));
            }, timeout);
        });
        return await Promise.race([fetchPromise, timeoutPromise]);
    } finally {
        if (timer) clearTimeout(timer);
    }
}

function normalizeApiBase(rawBase) {
    var value = String(rawBase || '').trim();
    if (!value) return '';
    if (!/^https?:\/\//i.test(value)) {
        value = 'http://' + value;
    }
    return value.replace(/\/+$/, '');
}

function uniqueStrings(list) {
    var out = [];
    for (var i = 0; i < list.length; i++) {
        var item = String(list[i] || '').trim();
        if (!item) continue;
        if (out.indexOf(item) === -1) out.push(item);
    }
    return out;
}

function buildApiBaseCandidates() {
    var bases = [];
    var addBase = function (value) {
        var normalized = normalizeApiBase(value);
        if (!normalized) return;
        if (bases.indexOf(normalized) === -1) bases.push(normalized);
    };

    try {
        var params = new URLSearchParams(window.location.search || '');
        addBase(params.get('api'));
    } catch (e2) {}
    addBase(apiBase);
    try {
        addBase(localStorage.getItem('aiba_api_base'));
    } catch (e) {}

    var hosts = [];
    try {
        if (window.location && window.location.hostname) {
            hosts.push(window.location.hostname);
        }
    } catch (e3) {}
    hosts.push('127.0.0.1');
    hosts.push('localhost');
    hosts = uniqueStrings(hosts);

    for (var h = 0; h < hosts.length; h++) {
        for (var p = 0; p < apiPortCandidates.length; p++) {
            addBase('http://' + hosts[h] + ':' + apiPortCandidates[p]);
        }
    }

    try {
        addBase(window.location.origin);
    } catch (e4) {}
    return bases;
}

function isAibaHealthPayload(payload) {
    if (!payload || typeof payload !== 'object') return false;
    return !!payload.ok && String(payload.service || '').trim() === 'aiba-api';
}

async function discoverApiBase(forceRescan) {
    if (!forceRescan && apiDiscoveryInFlight) return apiDiscoveryInFlight;

    var runner = (async function () {
        var candidates = buildApiBaseCandidates();
        if (!candidates.length) return apiBase;

        var probes = candidates.map(function (base, idx) {
            return (async function () {
                try {
                    var res = await fetchWithTimeout(base + '/api/health', null, 1000);
                    if (!res.ok) return null;
                    var payload = await res.json().catch(function () { return {}; });
                    if (!isAibaHealthPayload(payload)) return null;
                    return { base: base, idx: idx };
                } catch (e) {
                    return null;
                }
            })();
        });

        var results = await Promise.all(probes).catch(function () { return []; });
        var winner = null;
        for (var r = 0; r < results.length; r++) {
            var row = results[r];
            if (!row) continue;
            if (!winner || row.idx < winner.idx) {
                winner = row;
            }
        }
        if (winner && winner.base) {
            apiBase = winner.base;
            try {
                localStorage.setItem('aiba_api_base', apiBase);
            } catch (e2) {}
            return apiBase;
        }

        for (var i = 0; i < candidates.length; i++) {
            var base = candidates[i];
            try {
                var res2 = await fetchWithTimeout(base + '/api/health', null, 1300);
                if (!res2.ok) continue;
                var payload2 = await res2.json().catch(function () { return {}; });
                if (!isAibaHealthPayload(payload2)) continue;
                apiBase = base;
                try {
                    localStorage.setItem('aiba_api_base', apiBase);
                } catch (e3) {}
                return apiBase;
            } catch (e4) {
                continue;
            }
        }
        return apiBase;
    })();

    apiDiscoveryInFlight = runner;
    try {
        return await runner;
    } finally {
        apiDiscoveryInFlight = null;
    }
}

async function fetchApiWithTimeout(path, options, timeoutMs) {
    var apiPath = String(path || '');
    if (!apiPath.startsWith('/')) apiPath = '/' + apiPath;
    var requestMethod = String((options && options.method) || 'GET').toUpperCase();
    var isReplaySafeMethod =
        requestMethod === 'GET' ||
        requestMethod === 'HEAD' ||
        requestMethod === 'OPTIONS';

    var firstBase = apiBase;
    try {
        return await fetchWithTimeout(firstBase + apiPath, options, timeoutMs);
    } catch (firstErr) {
        try {
            await discoverApiBase(true);
        } catch (discoverErr) {}
        if (!isReplaySafeMethod) {
            throw firstErr;
        }
        var retryBase = apiBase || firstBase;
        return await fetchWithTimeout(retryBase + apiPath, options, timeoutMs);
    }
}

function getDefaultUiSettingsState() {
    return {
        language: 'en',
        theme: 'midnight',
        voiceSpeed: 1.0,
        voiceVolume: 1.0,
        personalityMode: 'balanced',
        responseLength: 'balanced',
        memoryEnabled: true,
        smartSuggestions: false,
        backgroundEffects: 'cinematic',
        soundEffects: false,
        notificationAlerts: true,
        batterySaver: false,
        animationQuality: 'high',
        gpuAcceleration: true,
        voiceDataControls: 'balanced'
    };
}

function loadUiSettingsState() {
    var defaults = getDefaultUiSettingsState();
    try {
        var raw = localStorage.getItem(uiSettingsStorageKey);
        if (!raw) return Object.assign({}, defaults);
        var parsed = JSON.parse(raw);
        if (!parsed || typeof parsed !== 'object') return Object.assign({}, defaults);
        return Object.assign({}, defaults, parsed);
    } catch (e) {
        return Object.assign({}, defaults);
    }
}

function saveUiSettingsState() {
    if (!uiSettingsState) return;
    try {
        localStorage.setItem(uiSettingsStorageKey, JSON.stringify(uiSettingsState));
    } catch (e) {}
}

function ensureSettingsPanelDom() {
    if (!document.getElementById('settingsBtn')) {
        var settingsBtn = document.createElement('button');
        settingsBtn.id = 'settingsBtn';
        settingsBtn.className = 'settings-btn';
        settingsBtn.type = 'button';
        settingsBtn.setAttribute('aria-label', 'Open Settings');
        settingsBtn.innerHTML = '<i class="bi bi-gear-fill"></i>';
        document.body.appendChild(settingsBtn);
    }

    if (document.getElementById('settingsPanel')) return;

    var panel = document.createElement('div');
    panel.id = 'settingsPanel';
    panel.className = 'settings-panel';
    panel.setAttribute('aria-hidden', 'true');
    panel.innerHTML =
        '<div class="settings-drawer" role="dialog" aria-modal="true" aria-labelledby="settingsTitle">' +
            '<div class="settings-head">' +
                '<h3 id="settingsTitle">Settings</h3>' +
                '<button id="closeSettingsBtn" class="settings-close" type="button" aria-label="Close settings">' +
                    '<i class="bi bi-x-lg"></i>' +
                '</button>' +
            '</div>' +
            '<div class="settings-body settings-scroll">' +
                '<div class="settings-group">' +
                    '<h4>General</h4>' +
                    '<label class="settings-field"><span>Language</span>' +
                        '<div class="settings-inline">' +
                            '<select id="speechLangSelect" class="settings-select">' +
                                '<option value="en">English</option>' +
                                '<option value="ur">Urdu</option>' +
                            '</select>' +
                            '<button id="applySpeechLangBtn" class="settings-chip-btn" type="button">Apply</button>' +
                        '</div>' +
                    '</label>' +
                    '<label class="settings-field"><span>App Theme</span>' +
                        '<select id="settingsThemeSelect" class="settings-select">' +
                            '<option value="midnight">Midnight Pro</option>' +
                            '<option value="slate">Slate Studio</option>' +
                            '<option value="glass">Glass Minimal</option>' +
                        '</select>' +
                    '</label>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>Response Usage</h4>' +
                    '<div class="settings-row"><span>Max Responses / Day</span><strong id="settingsDailyMaxResponses">--</strong></div>' +
                    '<div class="settings-row"><span>Remaining Today</span><strong id="settingsRemainingResponses">--</strong></div>' +
                    '<p id="settingsGeminiStatus" class="settings-note">Loading response usage...</p>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>Voice Settings</h4>' +
                    '<label class="settings-field"><span>Voice Speed</span>' +
                        '<div class="settings-range-wrap">' +
                            '<input id="settingsVoiceSpeed" type="range" min="0.70" max="1.30" step="0.01" />' +
                            '<strong id="settingsVoiceSpeedValue">1.00x</strong>' +
                        '</div>' +
                    '</label>' +
                    '<label class="settings-field"><span>Volume</span>' +
                        '<div class="settings-range-wrap">' +
                            '<input id="settingsVoiceVolume" type="range" min="0" max="1" step="0.05" />' +
                            '<strong id="settingsVoiceVolumeValue">100%</strong>' +
                        '</div>' +
                    '</label>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>AI Assistant</h4>' +
                    '<label class="settings-field"><span>AI Personality Mode</span>' +
                        '<select id="settingsPersonalityMode" class="settings-select">' +
                            '<option value="balanced">Balanced</option>' +
                            '<option value="professional">Professional</option>' +
                            '<option value="cute">Cute Friendly</option>' +
                        '</select>' +
                    '</label>' +
                    '<label class="settings-field"><span>Short / Long Responses</span>' +
                        '<select id="settingsResponseLength" class="settings-select">' +
                            '<option value="balanced">Balanced</option>' +
                            '<option value="short">Short</option>' +
                            '<option value="long">Long</option>' +
                        '</select>' +
                    '</label>' +
                    '<label class="settings-toggle"><span>Memory ON/OFF</span>' +
                        '<input id="settingsMemoryToggle" type="checkbox" checked />' +
                    '</label>' +
                    '<label class="settings-toggle"><span>Smart Suggestions</span>' +
                        '<input id="settingsSuggestionsToggle" type="checkbox" />' +
                    '</label>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>Appearance</h4>' +
                    '<label class="settings-field"><span>Background Effects</span>' +
                        '<select id="settingsBackgroundEffects" class="settings-select">' +
                            '<option value="cinematic">Cinematic</option>' +
                            '<option value="soft">Soft</option>' +
                            '<option value="minimal">Minimal</option>' +
                            '<option value="off">Off</option>' +
                        '</select>' +
                    '</label>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>Notifications</h4>' +
                    '<label class="settings-toggle"><span>Sound Effects</span>' +
                        '<input id="settingsSoundEffectsToggle" type="checkbox" checked />' +
                    '</label>' +
                    '<label class="settings-toggle"><span>Notification Alerts</span>' +
                        '<input id="settingsNotificationAlertsToggle" type="checkbox" checked />' +
                    '</label>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>Performance</h4>' +
                    '<label class="settings-toggle"><span>Battery Saver Mode</span>' +
                        '<input id="settingsBatterySaverToggle" type="checkbox" />' +
                    '</label>' +
                    '<label class="settings-field"><span>FPS / Animation Quality</span>' +
                        '<select id="settingsAnimationQuality" class="settings-select">' +
                            '<option value="high">High</option>' +
                            '<option value="medium">Medium</option>' +
                            '<option value="low">Low</option>' +
                        '</select>' +
                    '</label>' +
                    '<label class="settings-toggle"><span>GPU Acceleration</span>' +
                        '<input id="settingsGpuToggle" type="checkbox" checked />' +
                    '</label>' +
                    '<button id="settingsCacheCleanerBtn" class="settings-chip-btn settings-chip-wide" type="button">Cache Cleaner</button>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>Languages</h4>' +
                    '<p class="settings-caption">Supported: English, Urdu</p>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>Privacy &amp; Security</h4>' +
                    '<button id="settingsClearHistoryBtn" class="settings-chip-btn settings-chip-wide" type="button">Clear Conversation History</button>' +
                    '<button id="settingsDeleteMemoryBtn" class="settings-chip-btn settings-chip-wide" type="button">Delete Saved Memory</button>' +
                    '<button id="settingsPermissionsBtn" class="settings-chip-btn settings-chip-wide" type="button">Permissions</button>' +
                    '<label class="settings-field"><span>Voice Data Controls</span>' +
                        '<select id="settingsVoiceDataControls" class="settings-select">' +
                            '<option value="balanced">Balanced</option>' +
                            '<option value="minimal">Minimal</option>' +
                            '<option value="strict">Strict</option>' +
                        '</select>' +
                    '</label>' +
                '</div>' +

                '<div class="settings-group">' +
                    '<h4>About</h4>' +
                    '<div class="settings-row"><span>Version</span><strong>1.0</strong></div>' +
                    '<div class="settings-row"><span>Features Count</span><strong id="settingsFeaturesCount">Loading...</strong></div>' +
                    '<div class="settings-row"><span>Last Update</span><strong>1 June 2026</strong></div>' +
                    '<button id="settingsTermsBtn" class="settings-chip-btn settings-chip-wide" type="button">Terms &amp; Privacy</button>' +
                '</div>' +

            '</div>' +
        '</div>';

    var settingsBody = panel.querySelector('.settings-body');
    if (settingsBody && !settingsBody.querySelector('.settings-column')) {
        var groups = Array.prototype.slice.call(settingsBody.children).filter(function (child) {
            return child && child.classList && child.classList.contains('settings-group');
        });
        if (groups.length) {
            var leftColumn = document.createElement('div');
            var rightColumn = document.createElement('div');
            leftColumn.className = 'settings-column';
            rightColumn.className = 'settings-column';
            groups.forEach(function (group, index) {
                if (index % 2 === 0) {
                    leftColumn.appendChild(group);
                } else {
                    rightColumn.appendChild(group);
                }
            });
            settingsBody.appendChild(leftColumn);
            settingsBody.appendChild(rightColumn);
        }
    }

    document.body.appendChild(panel);
}

function applyResponseLengthMode(text) {
    var mode = String(responseLengthMode || 'balanced').toLowerCase();
    var value = String(text || '').trim();
    if (!value) return value;
    if (mode !== 'short') return value;

    var sentences = value.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [value];
    var clipped = sentences.slice(0, 2).join(' ').trim();
    if (clipped.length > 280) {
        clipped = clipped.slice(0, 280).trim();
        if (!/[.!?]$/.test(clipped)) clipped += '.';
    }
    return clipped;
}

function applyThemeClass(theme) {
    var value = String(theme || 'midnight').toLowerCase();
    var root = document.documentElement;
    var themeClasses = ['theme-midnight', 'theme-slate', 'theme-glass'];
    document.body.classList.remove.apply(document.body.classList, themeClasses);
    if (root && root.classList) {
        root.classList.remove.apply(root.classList, themeClasses);
    }

    var selected = 'theme-midnight';
    if (value === 'slate') selected = 'theme-slate';
    else if (value === 'glass') selected = 'theme-glass';

    document.body.classList.add(selected);
    if (root && root.classList) {
        root.classList.add(selected);
    }
}

function applyBackgroundEffectsClass(mode) {
    var value = String(mode || 'cinematic').toLowerCase();
    document.body.classList.remove('bgfx-cinematic', 'bgfx-soft', 'bgfx-minimal', 'bgfx-off');
    if (value === 'soft') document.body.classList.add('bgfx-soft');
    else if (value === 'minimal') document.body.classList.add('bgfx-minimal');
    else if (value === 'off') document.body.classList.add('bgfx-off');
    else document.body.classList.add('bgfx-cinematic');
}

function applyPerformanceClasses() {
    if (!uiSettingsState) return;
    document.body.classList.remove('quality-high', 'quality-medium', 'quality-low');
    var quality = String(uiSettingsState.animationQuality || 'high').toLowerCase();
    if (quality !== 'medium' && quality !== 'low') quality = 'high';

    if (uiSettingsState.batterySaver) quality = 'low';
    document.body.classList.add('quality-' + quality);
    document.body.classList.toggle('battery-saver', !!uiSettingsState.batterySaver);
    document.body.classList.toggle('gpu-accel-off', !uiSettingsState.gpuAcceleration);
}

function applyUiSettingsState() {
    if (!uiSettingsState) uiSettingsState = loadUiSettingsState();
    applyThemeClass(uiSettingsState.theme);
    applyBackgroundEffectsClass(uiSettingsState.backgroundEffects);
    applyPerformanceClasses();

    uiSettingsState.soundEffects = false;
    soundEffectsEnabled = false;
    notificationAlertsEnabled = !!uiSettingsState.notificationAlerts;
    memoryModeEnabled = !!uiSettingsState.memoryEnabled;
    responseLengthMode = String(uiSettingsState.responseLength || 'balanced');
    enableIdleProactivePrompts = !!uiSettingsState.smartSuggestions;
}

function syncSettingsPanelControls() {
    var langSelect = document.getElementById('speechLangSelect');
    if (langSelect) {
        langSelect.value = normalizeUiSpeechLanguage(speechLanguagePreference);
    }

    var themeSelect = document.getElementById('settingsThemeSelect');
    if (themeSelect) themeSelect.value = uiSettingsState.theme || 'midnight';

    var speedSlider = document.getElementById('settingsVoiceSpeed');
    var speedValue = document.getElementById('settingsVoiceSpeedValue');
    if (speedSlider) speedSlider.value = String(Number(speechSettings.rate || uiSettingsState.voiceSpeed || 1.0).toFixed(2));
    if (speedValue) speedValue.textContent = Number(speedSlider ? speedSlider.value : speechSettings.rate || 1.0).toFixed(2) + 'x';

    var volumeSlider = document.getElementById('settingsVoiceVolume');
    var volumeValue = document.getElementById('settingsVoiceVolumeValue');
    if (volumeSlider) volumeSlider.value = String(Number(speechSettings.volume || uiSettingsState.voiceVolume || 1.0).toFixed(2));
    if (volumeValue) volumeValue.textContent = Math.round(Number(volumeSlider ? volumeSlider.value : speechSettings.volume || 1.0) * 100) + '%';

    var personalitySelect = document.getElementById('settingsPersonalityMode');
    if (personalitySelect) personalitySelect.value = uiSettingsState.personalityMode || 'balanced';

    var responseSelect = document.getElementById('settingsResponseLength');
    if (responseSelect) responseSelect.value = uiSettingsState.responseLength || 'balanced';

    var memoryToggle = document.getElementById('settingsMemoryToggle');
    if (memoryToggle) memoryToggle.checked = !!uiSettingsState.memoryEnabled;

    var suggestionsToggle = document.getElementById('settingsSuggestionsToggle');
    if (suggestionsToggle) suggestionsToggle.checked = !!uiSettingsState.smartSuggestions;

    var bgEffectsSelect = document.getElementById('settingsBackgroundEffects');
    if (bgEffectsSelect) bgEffectsSelect.value = uiSettingsState.backgroundEffects || 'cinematic';

    var soundToggle = document.getElementById('settingsSoundEffectsToggle');
    if (soundToggle) soundToggle.checked = !!uiSettingsState.soundEffects;

    var notifToggle = document.getElementById('settingsNotificationAlertsToggle');
    if (notifToggle) notifToggle.checked = !!uiSettingsState.notificationAlerts;

    var batteryToggle = document.getElementById('settingsBatterySaverToggle');
    if (batteryToggle) batteryToggle.checked = !!uiSettingsState.batterySaver;

    var qualitySelect = document.getElementById('settingsAnimationQuality');
    if (qualitySelect) qualitySelect.value = uiSettingsState.animationQuality || 'high';

    var gpuToggle = document.getElementById('settingsGpuToggle');
    if (gpuToggle) gpuToggle.checked = !!uiSettingsState.gpuAcceleration;

    var voiceDataSelect = document.getElementById('settingsVoiceDataControls');
    if (voiceDataSelect) voiceDataSelect.value = uiSettingsState.voiceDataControls || 'balanced';
}

function syncVoiceSliderReadoutsFromDom() {
    var speedSlider = document.getElementById('settingsVoiceSpeed');
    var speedValue = document.getElementById('settingsVoiceSpeedValue');
    if (speedSlider && speedValue) {
        speedValue.textContent = Number(speedSlider.value || 1.0).toFixed(2) + 'x';
    }

    var volumeSlider = document.getElementById('settingsVoiceVolume');
    var volumeValue = document.getElementById('settingsVoiceVolumeValue');
    if (volumeSlider && volumeValue) {
        volumeValue.textContent = Math.round(Number(volumeSlider.value || 1.0) * 100) + '%';
    }
}

function queueVoiceSettingsSaveFromPanel() {
    if (voiceSettingsSaveTimer) clearTimeout(voiceSettingsSaveTimer);
    voiceSettingsSaveTimer = setTimeout(async function () {
        var speedSlider = document.getElementById('settingsVoiceSpeed');
        var volumeSlider = document.getElementById('settingsVoiceVolume');
        if (!speedSlider || !volumeSlider) return;

        var nextRate = Math.max(0.7, Math.min(1.3, Number(speedSlider.value) || 1.0));
        var nextVolume = Math.max(0, Math.min(1, Number(volumeSlider.value) || 1.0));
        speechSettings.rate = nextRate;
        speechSettings.volume = nextVolume;
        uiSettingsState.voiceSpeed = nextRate;
        uiSettingsState.voiceVolume = nextVolume;
        saveUiSettingsState();
        syncSettingsPanelControls();

        try {
            var res = await fetchApiWithTimeout('/api/voice-settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    speech_rate: nextRate,
                    speech_volume: nextVolume,
                    speech_language: normalizeUiSpeechLanguage(speechLanguagePreference)
                })
            }, 5500);
            if (res.ok) {
                var payload = await res.json().catch(function () { return {}; });
                if (payload.ok && payload.data) {
                    applyVoiceSettingsFromPayload(payload.data);
                }
            }
        } catch (e) {
            logRealtime('Voice settings update failed: ' + e.message);
        }
    }, 220);
}

async function applyPersonalityMode(mode) {
    var value = String(mode || 'balanced').toLowerCase();
    try {
        if (value === 'balanced') {
            await fetchApiWithTimeout('/api/roleplay', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled: false })
            }, 5000);
            return;
        }
        var persona = value === 'professional'
            ? 'a professional, concise, high-clarity AI assistant'
            : 'a cute South Asian girl assistant who is kind, clear, and natural';
        var style = value === 'professional' ? 'professional' : 'warm';
        await fetchApiWithTimeout('/api/roleplay', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ persona: persona, style: style })
        }, 5500);
    } catch (e) {
        logRealtime('Personality mode update failed: ' + e.message);
    }
}

async function hydrateSettingsAboutInfo() {
    var featureCount = document.getElementById('settingsFeaturesCount');
    if (!featureCount) return;
    try {
        var res = await fetchApiWithTimeout('/api/features', null, 4500);
        if (!res.ok) throw new Error('feature registry unavailable');
        var payload = await res.json().catch(function () { return {}; });
        var total = 0;
        if (payload && payload.data && Array.isArray(payload.data.aiba_features)) {
            total = payload.data.aiba_features.length;
        } else if (Array.isArray(payload.data)) {
            total = payload.data.length;
        }
        featureCount.textContent = String(total);
    } catch (e) {
        featureCount.textContent = 'N/A';
    }
}

async function hydrateSettingsLlmInfo() {
    var maxEl = document.getElementById('settingsDailyMaxResponses');
    var remainingEl = document.getElementById('settingsRemainingResponses');
    var statusEl = document.getElementById('settingsGeminiStatus');
    if (!maxEl || !remainingEl || !statusEl) return;
    try {
        var res = await fetchApiWithTimeout('/api/llm-settings', null, 4500);
        if (!res.ok) throw new Error('llm settings unavailable');
        var payload = await res.json().catch(function () { return {}; });
        var data = payload && payload.data ? payload.data : {};
        var max = Number(data.daily_max_responses);
        var remaining = data.remaining_today;
        var used = Number(data.requests_today);
        var lastError = String(data.last_error || '').toLowerCase();
        maxEl.textContent = Number.isFinite(max) && max >= 0 ? String(max) : 'N/A';
        remainingEl.textContent = remaining === null || remaining === undefined ? 'Unlimited' : String(remaining);
        if (/(429|quota|resource_exhausted|rate limit)/.test(lastError)) {
            statusEl.textContent = 'Cloud quota reached. Local answers are active until quota resets.';
        } else {
            statusEl.textContent = Number.isFinite(used) && used >= 0 ? ('Used today: ' + String(used)) : 'Usage updated.';
        }
    } catch (e) {
        maxEl.textContent = 'N/A';
        remainingEl.textContent = 'N/A';
        statusEl.textContent = 'Could not load response usage.';
    }
}

function setupSettingsControlBindings() {
    if (settingsControlsInitialized) return;
    settingsControlsInitialized = true;

    var themeSelect = document.getElementById('settingsThemeSelect');
    if (themeSelect) {
        themeSelect.addEventListener('change', function () {
            uiSettingsState.theme = String(this.value || 'midnight');
            applyUiSettingsState();
            saveUiSettingsState();
        });
    }

    var speedSlider = document.getElementById('settingsVoiceSpeed');
    if (speedSlider) {
        speedSlider.addEventListener('input', function () {
            var liveRate = Math.max(0.7, Math.min(1.3, Number(this.value) || 1.0));
            speechSettings.rate = liveRate;
            uiSettingsState.voiceSpeed = liveRate;
            saveUiSettingsState();
            syncVoiceSliderReadoutsFromDom();
            queueVoiceSettingsSaveFromPanel();
        });
    }

    var volumeSlider = document.getElementById('settingsVoiceVolume');
    if (volumeSlider) {
        volumeSlider.addEventListener('input', function () {
            var liveVolume = Math.max(0, Math.min(1, Number(this.value) || 1.0));
            speechSettings.volume = liveVolume;
            uiSettingsState.voiceVolume = liveVolume;
            saveUiSettingsState();
            syncVoiceSliderReadoutsFromDom();
            queueVoiceSettingsSaveFromPanel();
        });
    }

    var personalitySelect = document.getElementById('settingsPersonalityMode');
    if (personalitySelect) {
        personalitySelect.addEventListener('change', function () {
            uiSettingsState.personalityMode = String(this.value || 'balanced');
            saveUiSettingsState();
            applyPersonalityMode(uiSettingsState.personalityMode);
        });
    }

    var responseSelect = document.getElementById('settingsResponseLength');
    if (responseSelect) {
        responseSelect.addEventListener('change', function () {
            uiSettingsState.responseLength = String(this.value || 'balanced');
            responseLengthMode = uiSettingsState.responseLength;
            saveUiSettingsState();
        });
    }

    var memoryToggle = document.getElementById('settingsMemoryToggle');
    if (memoryToggle) {
        memoryToggle.addEventListener('change', function () {
            uiSettingsState.memoryEnabled = !!this.checked;
            memoryModeEnabled = uiSettingsState.memoryEnabled;
            saveUiSettingsState();
        });
    }

    var suggestionsToggle = document.getElementById('settingsSuggestionsToggle');
    if (suggestionsToggle) {
        suggestionsToggle.addEventListener('change', function () {
            uiSettingsState.smartSuggestions = !!this.checked;
            enableIdleProactivePrompts = uiSettingsState.smartSuggestions;
            saveUiSettingsState();
        });
    }

    var bgSelect = document.getElementById('settingsBackgroundEffects');
    if (bgSelect) {
        bgSelect.addEventListener('change', function () {
            uiSettingsState.backgroundEffects = String(this.value || 'cinematic');
            applyUiSettingsState();
            saveUiSettingsState();
        });
    }

    var soundToggle = document.getElementById('settingsSoundEffectsToggle');
    if (soundToggle) {
        soundToggle.addEventListener('change', function () {
            // Glass/click sound effects are intentionally disabled globally.
            uiSettingsState.soundEffects = false;
            soundEffectsEnabled = false;
            this.checked = false;
            saveUiSettingsState();
        });
    }

    var notifToggle = document.getElementById('settingsNotificationAlertsToggle');
    if (notifToggle) {
        notifToggle.addEventListener('change', function () {
            uiSettingsState.notificationAlerts = !!this.checked;
            notificationAlertsEnabled = uiSettingsState.notificationAlerts;
            saveUiSettingsState();
        });
    }

    var batteryToggle = document.getElementById('settingsBatterySaverToggle');
    if (batteryToggle) {
        batteryToggle.addEventListener('change', function () {
            uiSettingsState.batterySaver = !!this.checked;
            if (uiSettingsState.batterySaver) uiSettingsState.animationQuality = 'low';
            applyUiSettingsState();
            saveUiSettingsState();
            syncSettingsPanelControls();
        });
    }

    var qualitySelect = document.getElementById('settingsAnimationQuality');
    if (qualitySelect) {
        qualitySelect.addEventListener('change', function () {
            uiSettingsState.animationQuality = String(this.value || 'high');
            applyUiSettingsState();
            saveUiSettingsState();
        });
    }

    var gpuToggle = document.getElementById('settingsGpuToggle');
    if (gpuToggle) {
        gpuToggle.addEventListener('change', function () {
            uiSettingsState.gpuAcceleration = !!this.checked;
            applyUiSettingsState();
            saveUiSettingsState();
        });
    }

    var cacheCleanerBtn = document.getElementById('settingsCacheCleanerBtn');
    if (cacheCleanerBtn) {
        cacheCleanerBtn.addEventListener('click', async function () {
            var cleared = 0;
            try {
                for (var i = localStorage.length - 1; i >= 0; i--) {
                    var key = localStorage.key(i);
                    if (!key) continue;
                    if (key.indexOf('aiba_') === 0) {
                        localStorage.removeItem(key);
                        cleared += 1;
                    }
                }
            } catch (e) {}
            if (window.caches && typeof window.caches.keys === 'function') {
                try {
                    var keys = await window.caches.keys();
                    for (var j = 0; j < keys.length; j++) {
                        await window.caches.delete(keys[j]);
                    }
                } catch (e2) {}
            }
            uiSettingsState = loadUiSettingsState();
            applyUiSettingsState();
            syncSettingsPanelControls();
            showInlinePrompt('Cache cleaned. Removed ' + cleared + ' local settings keys.', 1800);
        });
    }

    var clearHistoryBtn = document.getElementById('settingsClearHistoryBtn');
    if (clearHistoryBtn) {
        clearHistoryBtn.addEventListener('click', function () {
            var log = document.getElementById('realtimeLog');
            if (log) log.textContent = '';
            showInlinePrompt('Conversation history on screen cleared.', 1800);
        });
    }

    var deleteMemoryBtn = document.getElementById('settingsDeleteMemoryBtn');
    if (deleteMemoryBtn) {
        deleteMemoryBtn.addEventListener('click', async function () {
            try {
                await fetchApiWithTimeout('/api/command', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ message: 'clear memory' })
                }, 7000);
                showInlinePrompt('Saved memory delete request sent.', 1800);
            } catch (e) {
                showInlinePrompt('Could not delete memory right now.', 1800);
            }
        });
    }

    var permissionsBtn = document.getElementById('settingsPermissionsBtn');
    if (permissionsBtn) {
        permissionsBtn.addEventListener('click', async function () {
            try {
                micBlockedCooldownUntil = 0;
                markUserInteraction();
                requestForegroundFocus();
                setBadge('voiceStatus', 'Voice: awaiting mic permission');
                updateSiriStatusText('Allow microphone access in browser');

                var micReady = await ensureMicrophonePermission({ forcePrompt: true });
                if (micReady) {
                    showInlinePrompt('Microphone access enabled.', 1800);
                    if (!isListeningMode) {
                        await startVoiceInteraction({ manualStart: false });
                    } else if (!isRecording && !isSpeaking && !isRequestInFlight) {
                        resumeListeningQuickly();
                    }
                    return;
                }

                // Fallback: open browser mic settings + OS privacy settings automatically.
                await fetchApiWithTimeout('/api/open-browser-mic-settings', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ site_url: String(window.location.origin || 'http://localhost:5200') })
                }, 7000);
                showInlinePrompt('Mic is blocked. Allow microphone for localhost/127.0.0.1, then tap once.', 5200);
            } catch (e) {
                showInlinePrompt('Could not enable microphone right now. Try again once.', 2600);
            }
        });
    }

    var voiceDataSelect = document.getElementById('settingsVoiceDataControls');
    if (voiceDataSelect) {
        voiceDataSelect.addEventListener('change', function () {
            uiSettingsState.voiceDataControls = String(this.value || 'balanced');
            saveUiSettingsState();
        });
    }

    var termsBtn = document.getElementById('settingsTermsBtn');
    if (termsBtn) {
        termsBtn.addEventListener('click', function () {
            showInlinePrompt('Terms & privacy are managed by your local app policy.', 1800);
        });
    }
}

// Initialize everything when DOM is ready
document.addEventListener('DOMContentLoaded', function () {
    isVoicePage = !!(document.body && document.body.classList.contains('voice-page'));
    window.addEventListener('storage', handleVoiceOwnerStorageChange);
    ensureSettingsPanelDom();
    uiSettingsState = loadUiSettingsState();
    applyUiSettingsState();
    initSiriWave();
    initSpeechRecognition();
    setupEventListeners();
    setupSettingsPanel();
    setupSettingsControlBindings();
    setupLanguageSwitcher();
    setupButtonSounds();
    initVoiceSystem();
    startIdleWatcher();
    setInterval(function () {
        recoverBusyStateIfStale(Date.now());
    }, 2200);
    scheduleForegroundFocusHints();

    // Make UI feel instant: render interaction layer first, then hydrate data in background.
    if (isVoicePage) {
        initVoicePageMode();
    } else {
        initMainVoiceOrbMode();
    }

    // Mic access should be requested from an explicit user gesture (orb/mic click).
    startMicStartFallbackLoop();

    setTimeout(function () {
        (async function () {
            try {
                await discoverApiBase(false);
            } catch (e) {}
            try {
                await checkApiStatus();
            } catch (e2) {}
            try {
                await loadVoiceSettings();
            } catch (e3) {}
            prewarmServerTtsSilently();
            syncSettingsPanelControls();
            try {
                await hydrateSettingsAboutInfo();
            } catch (e4) {}
            try {
                await hydrateSettingsLlmInfo();
            } catch (e5) {}
            logRealtime('Aiba realtime UI initialized.');
        })();
    }, 0);
});

window.addEventListener('beforeunload', function () {
    stopRecognitionKeepAlive();
    stopMicStartFallbackLoop();
    stopVoiceOwnerHeartbeat();
    releaseVoiceOwnerLock();
});

function logRealtime(line) {
    var log = document.getElementById('realtimeLog');
    if (!log) return;
    var stamp = new Date().toLocaleTimeString();
    log.textContent = '[' + stamp + '] ' + line + '\n' + log.textContent;
}

function setBadge(id, text) {
    var el = document.getElementById(id);
    if (el) el.textContent = text;
}

function openSettingsPanel() {
    var panel = document.getElementById('settingsPanel');
    if (!panel) return;
    panel.classList.add('open');
    panel.setAttribute('aria-hidden', 'false');
    document.body.classList.add('settings-open');
    var closeBtn = document.getElementById('closeSettingsBtn');
    if (closeBtn && typeof closeBtn.focus === 'function') {
        setTimeout(function () {
            closeBtn.focus();
        }, 10);
    }
}

function closeSettingsPanel() {
    var panel = document.getElementById('settingsPanel');
    if (!panel) return;
    panel.classList.remove('open');
    panel.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('settings-open');
    var settingsBtn = document.getElementById('settingsBtn');
    if (settingsBtn && typeof settingsBtn.focus === 'function') {
        setTimeout(function () {
            settingsBtn.focus();
        }, 10);
    }
}

function setupSettingsPanel() {
    var settingsBtn = document.getElementById('settingsBtn');
    var panel = document.getElementById('settingsPanel');
    var closeBtn = document.getElementById('closeSettingsBtn');

    if (settingsBtn) {
        settingsBtn.addEventListener('click', function () {
            syncSettingsPanelControls();
            hydrateSettingsLlmInfo().catch(function () {});
            openSettingsPanel();
        });
    }

    if (closeBtn) {
        closeBtn.addEventListener('click', closeSettingsPanel);
    }

    if (panel) {
        panel.addEventListener('click', function (e) {
            if (e.target === panel) {
                closeSettingsPanel();
            }
        });
    }

    document.addEventListener('keydown', function (e) {
        if (e.key !== 'Escape') return;
        if (!panel || !panel.classList.contains('open')) return;
        closeSettingsPanel();
    });
}

function syncMicButtonState() {
    var active = !!(isListeningMode || isRecording || isSpeaking || isRequestInFlight);
    var micBtn = document.getElementById('micbtn');
    if (micBtn) {
        micBtn.classList.toggle('is-active', active);
    }

    var orbs = getVoiceOrbs();
    for (var i = 0; i < orbs.length; i++) {
        var orb = orbs[i];
        if (!orb || isVoicePage) continue;
        orb.classList.toggle('is-active', active);
        orb.setAttribute('aria-pressed', active ? 'true' : 'false');
    }
}

function getVoiceOrbs() {
    return Array.from(document.querySelectorAll('.siriwave-orb'));
}

function getPrimaryVoiceOrb() {
    return document.getElementById('siriwave-overlay');
}

function shouldAutoStartVoice() {
    if (!isVoicePage) return false;
    try {
        var params = new URLSearchParams(window.location.search);
        var raw = params.get('autostart');
        if (raw === null || raw === undefined || raw === '') {
            return true;
        }
        var v = String(raw).toLowerCase();
        return !(v === '0' || v === 'false' || v === 'no');
    } catch (e) {
        return true;
    }
}

function initVoicePageMode() {
    scheduleMicPrimeOnUiOpen();
    if (shouldAutoStartVoice()) {
        showSiriWave(true);
        updateSiriStatusText('Connecting voice...');
        setBadge('voiceStatus', 'Voice: connecting...');
    } else {
        showSiriWave(false);
        updateSiriStatusText('Tap orb to start microphone');
        setBadge('voiceStatus', 'Voice: standby');
        showInlinePrompt('Tap the orb once to start listening.', 2200);
    }
    syncMicButtonState();
    if (shouldAutoStartVoice() && recognition) {
        setTimeout(function () {
            if (!isListeningMode) {
                startVoiceInteraction({ manualStart: false }).catch(function () {});
            }
        }, 180);
    }
}

function initMainVoiceOrbMode() {
    hideSiriWave();
    updateSiriStatusText('Allow microphone access in browser');
    setBadge('voiceStatus', 'Voice: awaiting mic permission');
    syncMicButtonState();
    scheduleMicPrimeOnUiOpen();
    // Keep gesture fallback, but also attempt automatic mic prompt/start on boot.
    configureWakeUpPhraseForHandsFree().catch(function () {});
    var activateOnce = function () {
        document.removeEventListener('click', activateOnce, true);
        document.removeEventListener('keydown', activateOnce, true);
        if (isVoicePage || !recognition) return;
        if (!isListeningMode) {
            startVoiceInteraction({ manualStart: true }).catch(function () {});
            return;
        }
        if (!isRecording && !isSpeaking && !isRequestInFlight) {
            resumeListeningQuickly();
        }
    };
    document.addEventListener('click', activateOnce, true);
    document.addEventListener('keydown', activateOnce, true);

    // If startup attempt happened while tab/app window was unfocused, retry only
    // when user has already enabled listening mode.
    var retryMainAutoListen = function () {
        if (isVoicePage || !recognition) return;
        var now = Date.now();
        if ((now - lastMainAutoListenAttemptAt) < 650) return;
        lastMainAutoListenAttemptAt = now;
        if (isListeningMode) {
            if (!isRecording && !isSpeaking && !isRequestInFlight) {
                resumeListeningQuickly();
            }
        }
    };
    window.addEventListener('focus', retryMainAutoListen);
    window.addEventListener('pageshow', retryMainAutoListen);
    document.addEventListener('visibilitychange', function () {
        if (!document.hidden) retryMainAutoListen();
    });

    if (!mainAutoMicBootAttempted) {
        mainAutoMicBootAttempted = true;
        setTimeout(requestAutomaticMicAccessOnMainBoot, 120);
    }
}

async function configureWakeUpPhraseForHandsFree() {
    if (isVoicePage) return;
    var normalizedCurrentWake = normalizeWakeWordText(wakeWordPhrase || '');
    var shouldUpdate = (!wakeWordEnabled) || normalizedCurrentWake !== defaultWakeUpPhrase;
    if (!shouldUpdate) return;

    try {
        var res = await fetchApiWithTimeout('/api/voice-settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                wake_word_enabled: true,
                wake_word: defaultWakeUpPhrase
            })
        }, 6000);
        if (!res.ok) return;
        var payload = await res.json();
        if (payload.ok && payload.data) {
            applyVoiceSettingsFromPayload(payload.data);
            logRealtime('Hands-free wake phrase set to: "' + defaultWakeUpPhrase + '".');
        }
    } catch (e) {
        logRealtime('Wake phrase auto-config failed: ' + e.message);
    }
}

async function startMainHandsFreeWakeMode() {
    if (isVoicePage || mainHandsFreeBooted) return;
    mainHandsFreeBooted = true;

    wakeWordEnabled = true;
    wakeWordPhrase = defaultWakeUpPhrase;
    // Allow immediate first command after backend startup without forcing wake phrase.
    wakeWordAcknowledgedAt = Date.now();
    // Do not block microphone startup on network/config calls.
    configureWakeUpPhraseForHandsFree().catch(function () {});
    showSiriWave(false);
    updateSiriStatusText('Say: Aiba Wake Up');

    if (!isListeningMode) {
        startVoiceInteraction({ manualStart: false }).catch(function () {});
    }
}

async function speakWakeUpGreeting(rawWakeText, wakeMeta) {
    var meta = wakeMeta || {};
    var nowTs = Date.now();
    if ((nowTs - lastWakeGreetingAt) < 3500) {
        if (meta && meta.wakeOnly) {
            showInlinePrompt('Welcome back. I am here.', 1300);
        }
        updateSiriStatusText('Listening after wake word...');
        return;
    }
    lastWakeGreetingAt = nowTs;

    var normalizedWakeText = normalizeWakeWordText(rawWakeText || '');
    var normalizedAlias = normalizeWakeWordText(meta.matchedAlias || '');
    var isWakeUpPhrase =
        normalizedWakeText.indexOf('aiba wake up') !== -1 ||
        normalizedAlias.indexOf('aiba wake up') !== -1 ||
        isUrduWakePhraseText(rawWakeText || '') ||
        !!meta.wakeOnly;

    if (!speakWakeGreetingEnabled && isWakeUpPhrase) {
        showInlinePrompt('I am listening.', 1500);
        updateSiriStatusText('Listening after wake word...');
        if (isListeningMode) {
            resumeListeningQuickly();
        }
        return;
    }

    if (isWakeUpPhrase) {
        var useUrduWelcome = /[\u0600-\u06FF]/.test(String(rawWakeText || '')) || isUrduWakePhraseText(rawWakeText || '');
        var welcomePrompts = useUrduWelcome
            ? [
                'ویلکم بیک، میں حاضر ہوں۔',
                'خوش آمدید، میں سن رہی ہوں۔',
                'جی، میں واپس آ گئی ہوں۔'
            ]
            : [
                'Welcome back. I am here with you.',
                'Hey, welcome back. Good to hear your voice.',
                'Welcome back. Tell me what you feel like doing.'
            ];
        var welcomeSpeech = useUrduWelcome
            ? [
                'ویلکم بیک، میں حاضر ہوں۔ اب آپ کیا کرنا چاہتے ہیں؟',
                'خوش آمدید، میں سن رہی ہوں۔ بتائیں میں کیسے مدد کروں؟',
                'جی، میں واپس آ گئی ہوں۔ بتائیں اب کیا کروں؟'
            ]
            : [
                'Welcome back. I am here and listening. What would you like to do now?',
                'Hey, welcome back. Good to hear your voice. How can I help you now?',
                'Welcome back. I am ready. Tell me what you want to do.'
            ];
        var pick = Math.floor(Math.random() * welcomePrompts.length);
        showInlinePrompt(welcomePrompts[pick], 2600);
        await speakText(welcomeSpeech[pick], {
            resumeListening: true,
            useOverlay: true,
            wakeGreeting: true,
            userText: rawWakeText || ''
        });
        return;
    }

    showInlinePrompt('Ji, boliye.', 1200);
    updateSiriStatusText('Listening after wake word...');
}

function markUserInteraction() {
    lastUserInteractionTs = Date.now();
}

function showInlinePrompt(text, durationMs, options) {
    options = options || {};
    if (!notificationAlertsEnabled && !options.force) return;
    var prompt = document.getElementById('inlinePrompt');
    if (!prompt) return;
    var clean = String(text || '').trim();
    if (!clean) return;

    prompt.textContent = clean;
    prompt.classList.add('is-visible');

    if (inlinePromptHideTimer) clearTimeout(inlinePromptHideTimer);
    var timeoutMs = Math.max(2500, Number(durationMs) || 10000);
    inlinePromptHideTimer = setTimeout(function () {
        prompt.classList.remove('is-visible');
    }, timeoutMs);
}

function clearSearchInputBar() {
    var input = document.getElementById('searchInput');
    if (!input) return;
    if (String(input.value || '').trim()) {
        input.value = '';
    }
}

function resetRecentVoiceTranscript(extraMuteMs) {
    var muteMs = Math.max(0, Number(extraMuteMs) || 0);
    lastTranscriptProcessed = '';
    lastTranscriptSignature = '';
    lastTranscriptProcessedAt = Date.now();
    if (muteMs > 0) {
        var until = Date.now() + muteMs;
        if (until > ignoreTranscriptsUntil) {
            ignoreTranscriptsUntil = until;
        }
    }
}

function clearRecentSpeechGuards() {
    recentVoiceCommandSignature = '';
    recentVoiceCommandAt = 0;
    clearVoiceCommandInProgress();
    recentSpokenResponseSignature = '';
    recentSpokenResponseAt = 0;
    recentSpokenResponseCommandSignature = '';
    recentHandledVoiceCommands = [];
    lastAssistantSpeechSignature = '';
    lastAssistantSpeechFinishedAt = 0;
    lastAcceptedVoiceResultSignature = '';
    lastAcceptedVoiceResultAt = 0;
    lastRecognitionEventSignature = '';
    lastRecognitionEventAt = 0;
}

function clearVoiceCommandInProgress(signature) {
    if (!voiceCommandInProgressSignature) return;
    if (signature && voiceCommandInProgressSignature !== signature) return;
    voiceCommandInProgressSignature = '';
    voiceCommandInProgressAt = 0;
}

function invalidatePendingAssistantResponse(reason) {
    requestSerialCounter += 1;
    clearVoiceCommandInProgress();
    if (isRequestInFlight) {
        isRequestInFlight = false;
        requestStartedAt = 0;
        if (reason) {
            logRealtime('Cancelled pending assistant response: ' + reason + '.');
        }
    }
}

function stopAssistantSpeechNow() {
    if (speechWatchdogTimer) {
        clearTimeout(speechWatchdogTimer);
        speechWatchdogTimer = null;
    }
    stopRemoteTtsAudio();
    if (synthesis && typeof synthesis.cancel === 'function') {
        try {
            synthesis.cancel();
        } catch (e) {}
    }
    if (speakingVisualSyncTimer) {
        clearInterval(speakingVisualSyncTimer);
        speakingVisualSyncTimer = null;
    }
    isSpeaking = false;
    speakingStartedAt = 0;
    syncMicButtonState();
    if (isListeningMode) {
        setBadge('voiceStatus', 'Voice: waiting for speech');
        showSiriWave(true);
        setResponseSunState('listening');
        updateSiriStatusText('Aiba is Listening...');
        setTimeout(resumeListeningQuickly, 40);
    } else {
        updateSiriStatusText('Aiba is Ready');
        setResponseSunState('thinking');
    }
}

function recoverBusyStateIfStale(nowTs) {
    var now = Number(nowTs) || Date.now();
    var recovered = false;
    var requestStaleMs = Math.max(18000, Math.min(32000, responseRequestTimeoutMs + 2500));
    var speechStaleMs = 90000;

    if (isRequestInFlight && requestStartedAt > 0 && (now - requestStartedAt) > requestStaleMs) {
        isRequestInFlight = false;
        requestStartedAt = 0;
        recovered = true;
        logRealtime('Recovered stale request lock.');
    }

    if (isSpeaking && speakingStartedAt > 0 && (now - speakingStartedAt) > speechStaleMs) {
        isSpeaking = false;
        speakingStartedAt = 0;
        if (speechWatchdogTimer) {
            clearTimeout(speechWatchdogTimer);
            speechWatchdogTimer = null;
        }
        stopRemoteTtsAudio();
        if (synthesis && typeof synthesis.cancel === 'function') {
            try {
                synthesis.cancel();
            } catch (e) {}
        }
        recovered = true;
        logRealtime('Recovered stale speaking lock.');
    }

    if (recovered) {
        syncMicButtonState();
        if (isListeningMode && !isRecording) {
            setTimeout(startRecognitionSafe, 80);
        }
    }
    return recovered;
}

function pickProactiveFallbackPrompt() {
    if (!proactiveFallbackPrompts.length) return 'Are you there?';
    var next = proactiveFallbackPrompts[proactiveFallbackIndex % proactiveFallbackPrompts.length];
    proactiveFallbackIndex += 1;
    return next;
}

function resolveProactivePromptText(rawText) {
    var clean = sanitizeForSpeech(rawText);
    if (clean && clean.trim()) return clean.trim();
    return pickProactiveFallbackPrompt();
}

function shouldArmOpeningSilenceFollowup(responseText) {
    var clean = String(responseText || '').trim();
    if (!clean) return false;
    var normalized = clean.replace(/\s+/g, ' ').toLowerCase();
    return /^opening\b/.test(normalized) || /^i opened\b/.test(normalized);
}

function armOpeningSilenceFollowupWatch() {
    if (!isListeningMode) return;
    openingSilenceFollowupArmed = true;
    openingSilenceFollowupArmedAt = Date.now();
}

function clearOpeningSilenceFollowupWatch() {
    openingSilenceFollowupArmed = false;
    openingSilenceFollowupArmedAt = 0;
}

async function maybeTriggerOpeningSilenceFollowup(nowTs) {
    if (!openingSilenceFollowupArmed) return false;
    if (!isListeningMode) return false;
    if (isSpeaking || isRequestInFlight) return false;
    if ((nowTs - openingSilenceFollowupArmedAt) < openingSilenceFollowupMs) return false;

    clearOpeningSilenceFollowupWatch();
    var followup = 'Are you there?';
    logRealtime('Post-open silence check-in: ' + followup);
    showInlinePrompt(followup, 2200);
    showSiriWave(false);
    // Mic can stay active in hands-free mode; briefly stop capture so proactive speech can play.
    if (isRecording && recognition) {
        try {
            recognition.abort();
        } catch (e) {}
    }
    try {
        await speakText(followup, { resumeListening: isListeningMode, useOverlay: true });
    } catch (e) {
        logRealtime('Post-open silence check-in failed: ' + ((e && e.message) || e));
    }
    return true;
}

async function checkApiStatus() {
    try {
        var res = await fetchApiWithTimeout('/api/health', null, 2500);
        if (!res.ok) throw new Error('API health failed');
        var payload = await res.json();
        setBadge('apiStatus', 'API: online @ ' + (payload.api_port || '5201'));
        logRealtime('API online.');
    } catch (e) {
        setBadge('apiStatus', 'API: offline');
        logRealtime('API offline: ' + e.message);
        var now = Date.now();
        if (now - apiOfflinePromptedAt > 10000) {
            apiOfflinePromptedAt = now;
            showInlinePrompt('Backend is offline. Run Aiba launcher, then refresh this page.', 7000);
        }
    }
}

function applyVoiceSettingsFromPayload(data) {
    if (!data || typeof data !== 'object') return;
    if (typeof data.speech_rate === 'number') speechSettings.rate = data.speech_rate;
    if (typeof data.speech_pitch === 'number') speechSettings.pitch = data.speech_pitch;
    if (typeof data.speech_volume === 'number') speechSettings.volume = data.speech_volume;
    var payloadAutoDetect = typeof data.auto_language_detection === 'boolean'
        ? data.auto_language_detection
        : autoLanguageDetection;
    if (typeof data.auto_language_detection === 'boolean') {
        autoLanguageDetection = data.auto_language_detection;
    }
    if (typeof data.speech_language === 'string') {
        var langPref = normalizeLangCode(data.speech_language);
        if (!langPref || langPref === 'auto') {
            if (payloadAutoDetect) {
                speechLanguagePreference = 'auto';
            } else {
                speechLanguagePreference = normalizeUiSpeechLanguage((uiSettingsState && uiSettingsState.language) || 'en');
            }
        } else {
            speechLanguagePreference = langPref;
        }
    }
    if (typeof data.recognition_language === 'string') {
        var recLang = normalizeLangCode(data.recognition_language);
        recognitionLanguagePreference = recLang || 'en-us';
    } else {
        recognitionLanguagePreference = 'en-us';
    }
    var requestedVoice = String(data.tts_voice || '').trim();
    if (requestedVoice) {
        fixedPakistaniServerVoice = requestedVoice;
        var requestedLower = requestedVoice.toLowerCase();
        if (requestedLower.indexOf('ur-') === 0) {
            fixedPakistaniUrduServerVoice = requestedVoice;
        } else {
            fixedPakistaniUrduServerVoice = 'ur-PK-UzmaNeural';
        }
    } else {
        fixedPakistaniServerVoice = 'en-IN-NeerjaNeural';
        fixedPakistaniUrduServerVoice = 'ur-PK-UzmaNeural';
    }
    if (typeof data.wake_word_enabled === 'boolean') {
        wakeWordEnabled = data.wake_word_enabled;
        if (wakeWordEnabled && isListeningMode && wakeWordAcknowledgedAt <= 0) {
            wakeWordAcknowledgedAt = Date.now();
        }
    }
    if (typeof data.wake_word === 'string' && data.wake_word.trim()) {
        wakeWordPhrase = data.wake_word.trim().toLowerCase();
    }
    normalizeNaturalSpeechSettings();
    if (uiSettingsState) {
        uiSettingsState.voiceSpeed = speechSettings.rate;
        uiSettingsState.voiceVolume = speechSettings.volume;
        uiSettingsState.language = normalizeUiSpeechLanguage(speechLanguagePreference);
        saveUiSettingsState();
    }
    syncLanguageSwitcherUI();
    syncSettingsPanelControls();
}

async function loadVoiceSettings() {
    try {
        var res = await fetchApiWithTimeout('/api/voice-settings', null, 4000);
        if (!res.ok) return;
        var payload = await res.json();
        if (!payload.ok || !payload.data) return;
        applyVoiceSettingsFromPayload(payload.data);
        logRealtime(
            'Loaded voice settings: rate=' +
            speechSettings.rate +
            ', pitch=' +
            speechSettings.pitch +
            ', volume=' +
            speechSettings.volume +
            ', language=' +
            speechLanguagePreference +
            ', recognition=' +
            recognitionLanguagePreference +
            ', autoDetect=' +
            autoLanguageDetection +
            ', wakeWord=' +
            wakeWordEnabled +
            ' (' +
            wakeWordPhrase +
            ')'
        );
    } catch (e) {
        logRealtime('Voice settings fetch failed: ' + e.message);
    }
}

function normalizeUiSpeechLanguage(code) {
    var root = getLangRoot(code);
    return root === 'ur' ? 'ur' : 'en';
}

function resolveRecognitionLangForSpeechCode(code) {
    var root = getLangRoot(code);
    return root === 'ur' ? 'ur-pk' : 'en-us';
}

function syncLanguageSwitcherUI() {
    var select = document.getElementById('speechLangSelect');
    if (!select) return;
    select.value = normalizeUiSpeechLanguage(speechLanguagePreference);
}

async function setSpeechLanguageFromUI(langCode) {
    var normalized = normalizeUiSpeechLanguage(langCode);
    resetRecentVoiceTranscript(2600);
    clearSearchInputBar();
    var res = await fetchApiWithTimeout('/api/voice-settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            speech_language: normalized,
            recognition_language: resolveRecognitionLangForSpeechCode(normalized),
            auto_language_detection: false
        })
    }, 6000);
    if (!res.ok) {
        var errorDetail = await res.text().catch(function () { return ''; });
        throw new Error('Language switch failed (' + res.status + ')' + (errorDetail ? ': ' + errorDetail : ''));
    }
    var payload = await res.json();
    if (!payload.ok || !payload.data) {
        throw new Error(payload.error || 'Language switch failed');
    }
    applyVoiceSettingsFromPayload(payload.data);
    if (recognition) {
        try {
            recognition.abort();
        } catch (e) {}
        recognition.lang = resolveRecognitionLanguage();
        if (isListeningMode && !isSpeaking && !isRequestInFlight) {
            setTimeout(resumeListeningQuickly, 180);
        }
    }
    var promptText = normalized === 'ur' ? 'اردو زبان فعال ہو گئی ہے۔' : 'English language is active now.';
    showInlinePrompt(promptText, 2400);
}

function setupLanguageSwitcher() {
    var select = document.getElementById('speechLangSelect');
    var applyBtn = document.getElementById('applySpeechLangBtn');
    if (!select) return;
    syncLanguageSwitcherUI();

    function finishLanguageSwitchInteraction() {
        var shouldResumeListening = resumeListeningAfterLanguageSwitch;
        resumeListeningAfterLanguageSwitch = false;
        isLanguageSwitching = false;
        languageSwitchMuteUntil = Math.max(languageSwitchMuteUntil, Date.now() + 1500);
        clearRecentSpeechGuards();
        if (!shouldResumeListening) return;
        isListeningMode = true;
        syncMicButtonState();
        setBadge('voiceStatus', 'Voice: waiting for speech');
        showSiriWave(true);
        setResponseSunState('listening');
        updateSiriStatusText('Aiba is Listening...');
        setTimeout(function () {
            if (!isListeningMode || isSpeaking || isRequestInFlight) return;
            startRecognitionKeepAlive();
            startRecognitionSafe();
        }, 180);
    }

    function interruptForLanguageSwitch(trigger) {
        if (!isLanguageSwitching) {
            resumeListeningAfterLanguageSwitch = !!isListeningMode;
        }
        isLanguageSwitching = true;
        languageSwitchMuteUntil = Date.now() + 2400;
        if (isListeningMode) {
            isListeningMode = false;
            stopRecognitionKeepAlive();
        }
        setBadge('voiceStatus', 'Voice: switching language...');
        updateSiriStatusText('Switching language...');
        syncMicButtonState();
        var hadSpeech = isSpeaking;
        var hadRequest = isRequestInFlight;
        if (hadRequest) {
            invalidatePendingAssistantResponse('language switch');
        } else {
            requestSerialCounter += 1;
        }
        if (hadSpeech) {
            stopAssistantSpeechNow();
        }
        if (recognition && isRecording) {
            try {
                recognition.abort();
            } catch (e) {}
        }
        clearSearchInputBar();
        resetRecentVoiceTranscript(1500);
        clearRecentSpeechGuards();
        if (hadSpeech || hadRequest) {
            logRealtime('Language switch interrupted active assistant turn (' + trigger + ').');
        }
    }

    async function submitSelection() {
        interruptForLanguageSwitch('change');
        var requested = normalizeUiSpeechLanguage(select.value);
        if (requested === normalizeUiSpeechLanguage(speechLanguagePreference)) {
            finishLanguageSwitchInteraction();
            return;
        }
        try {
            if (applyBtn) applyBtn.disabled = true;
            select.disabled = true;
            if (recognition) {
                try {
                    recognition.abort();
                } catch (e) {}
            }
            resetRecentVoiceTranscript(2600);
            await setSpeechLanguageFromUI(requested);
            logRealtime('Voice language switched to ' + requested.toUpperCase() + ' from UI.');
        } catch (e) {
            showInlinePrompt(e.message || 'Unable to switch language right now.', 2600);
            syncLanguageSwitcherUI();
        } finally {
            select.disabled = false;
            if (applyBtn) applyBtn.disabled = false;
            finishLanguageSwitchInteraction();
        }
    }

    if (applyBtn) {
        applyBtn.addEventListener('click', function () {
            submitSelection();
        });
    } else {
        // Fallback for legacy UIs where Apply button may be unavailable.
        select.addEventListener('change', submitSelection);
    }
}

function setupButtonSounds() {
    document.addEventListener('click', function (event) {
        browserPlaybackNeedsUserGesture = false;
        // Keep gesture tracking for browser playback policies, but never play SFX.
        markUserInteraction();
    }, true);
}

function initAudioContext() {
    try {
        if (!audioContext) {
            audioContext = new (window.AudioContext || window.webkitAudioContext)();
        }
        if (audioContext.state === 'suspended') {
            audioContext.resume();
        }
    } catch (e) {
        console.log('Audio context error:', e);
    }
    return audioContext;
}

function playGlassSound() {
    // Fully disabled: user requested no click/start glass sound.
    return;
}

function initSiriWave() {
    setResponseSunState('thinking');
}

function setResponseSunState(state) {
    var nextState = String(state || 'thinking').trim().toLowerCase();
    if (nextState !== 'listening' && nextState !== 'thinking' && nextState !== 'speaking') {
        nextState = 'thinking';
    }
    if (currentResponseSunState === nextState) return;
    var orbs = getVoiceOrbs();
    if (!orbs.length) return;
    for (var i = 0; i < orbs.length; i++) {
        var orb = orbs[i];
        orb.classList.remove('state-listening', 'state-thinking', 'state-speaking');
        orb.classList.add('state-' + nextState);
    }
    currentResponseSunState = nextState;
}

function updateSiriStatusText(text) {
    var labels = document.querySelectorAll('.siriwave-orb .siri-text');
    if (!labels || !labels.length) return;
    for (var i = 0; i < labels.length; i++) {
        labels[i].textContent = text;
    }
}

function showSiriWave(recording) {
    var primaryOverlay = getPrimaryVoiceOrb();
    if (!primaryOverlay) return;
    siriWaveVisible = true;

    if (isVoicePage) {
        primaryOverlay.classList.add('active');
    }

    if (recording) {
        updateSiriStatusText('Aiba is Listening...');
    } else if (isSpeaking) {
        updateSiriStatusText('Aiba is Speaking...');
    } else {
        updateSiriStatusText('Aiba is Thinking...');
    }

    updateSiriWaveAnimation(recording);
}

function updateSiriWaveAnimation(recording) {
    if (recording) {
        setResponseSunState('listening');
        return;
    }

    if (isSpeaking) {
        setResponseSunState('speaking');
    } else {
        setResponseSunState('thinking');
    }
}

function hideSiriWave() {
    var primaryOverlay = getPrimaryVoiceOrb();
    if (!primaryOverlay) return;
    siriWaveVisible = false;
    if (isVoicePage) {
        primaryOverlay.classList.remove('active');
    }
    setResponseSunState('thinking');
}

function navigateWithIntent(url) {
    var target = String(url || '').trim();
    if (!target) return;
    try {
        if (typeof eel !== 'undefined' && typeof eel.mark_intentional_page_switch === 'function') {
            eel.mark_intentional_page_switch(target)();
        }
    } catch (e) {}
    setTimeout(function () {
        window.location.href = target;
    }, 40);
}

function setupEventListeners() {
    var closeBtn = document.getElementById('close-siri');
    if (closeBtn) {
        closeBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            exitVoiceExperience();
        });
    }

    function toggleVoiceFromOrb() {
        if (isRequestInFlight) {
            updateSiriStatusText('Aiba is Thinking...');
            return;
        }
        if (isSpeaking) {
            updateSiriStatusText('Aiba is Speaking...');
            return;
        }
        if (!isListeningMode) {
            startVoiceInteraction({ manualStart: true }).catch(function () {});
        } else {
            stopListeningMode();
            hideSiriWave();
            updateSiriStatusText('Say: Aiba Wake Up');
        }
    }

    var orbs = getVoiceOrbs();
    for (var i = 0; i < orbs.length; i++) {
        (function (overlay) {
            overlay.addEventListener('click', function (e) {
                if (isVoicePage) {
                    if (e.target && e.target.closest && e.target.closest('#close-siri')) {
                        return;
                    }
                    if (isRequestInFlight) {
                        updateSiriStatusText('Aiba is Thinking...');
                        return;
                    }
                    if (isSpeaking) {
                        updateSiriStatusText('Aiba is Speaking...');
                        return;
                    }
                    if (!isListeningMode) {
                        startVoiceInteraction({ manualStart: true }).catch(function () {});
                    } else {
                        stopListeningMode();
                        showSiriWave(false);
                        updateSiriStatusText('Tap orb to start microphone');
                    }
                    return;
                }
                if (e.target && e.target.closest && e.target.closest('#close-siri')) {
                    return;
                }
                toggleVoiceFromOrb();
            });

            overlay.addEventListener('keydown', function (e) {
                if (isVoicePage) return;
                if (e.key !== 'Enter' && e.key !== ' ') return;
                e.preventDefault();
                toggleVoiceFromOrb();
            });
        })(orbs[i]);
    }

    document.addEventListener('keydown', function (e) {
        if (e.key !== 'Escape') return;
        var settingsPanel = document.getElementById('settingsPanel');
        if (settingsPanel && settingsPanel.classList.contains('open')) {
            closeSettingsPanel();
            return;
        }
        if (isVoicePage) {
            exitVoiceExperience();
            return;
        }
        if (siriWaveVisible) {
            stopListeningMode();
            hideSiriWave();
        }
    });

    var micBtn = document.getElementById('micbtn');
    if (micBtn) {
        micBtn.addEventListener('click', function () {
            if (!isListeningMode) {
                startVoiceInteraction({ manualStart: true }).catch(function () {});
            } else {
                stopListeningMode();
                hideSiriWave();
                updateSiriStatusText(isVoicePage ? 'Aiba is Ready' : 'Say: Aiba Wake Up');
            }
        });
    }

    var searchInput = document.getElementById('searchInput');
    if (searchInput) {
        searchInput.addEventListener('keydown', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                if (isRequestInFlight || isSpeaking) {
                    updateSiriStatusText('Aiba is busy. Please wait...');
                    return;
                }
                var text = this.value.trim();
                if (text) {
                    processUserInput(text, { fromVoice: false });
                }
            }
        });
    }

    var runBtn = document.getElementById('runLiveTestsBtn');
    if (runBtn) {
        runBtn.addEventListener('click', runLiveTestsPanel);
    }

    var exportBtn = document.getElementById('exportResponsesBtn');
    if (exportBtn) {
        exportBtn.addEventListener('click', exportResponsesPanel);
    }

    var roleplayBtn = document.getElementById('toggleRoleplayBtn');
    if (roleplayBtn) {
        roleplayBtn.addEventListener('click', toggleRoleplayPanel);
    }

    document.addEventListener('mousemove', markUserInteraction);
    document.addEventListener('keypress', markUserInteraction);
}

function loadFixedPakistaniVoiceRecord() {
    if (fixedPakistaniVoiceRecord) return fixedPakistaniVoiceRecord;
    try {
        var raw = localStorage.getItem(fixedPakistaniVoiceLockKey);
        if (!raw) return null;
        var parsed = JSON.parse(raw);
        if (!parsed || typeof parsed !== 'object') return null;
        var record = {
            voiceURI: String(parsed.voiceURI || '').trim(),
            name: String(parsed.name || '').trim(),
            lang: String(parsed.lang || '').trim()
        };
        if (!record.voiceURI && !record.name) return null;
        fixedPakistaniVoiceRecord = record;
        return fixedPakistaniVoiceRecord;
    } catch (e) {
        return null;
    }
}

function persistFixedPakistaniVoiceRecord(voice) {
    if (!voice) return;
    var record = {
        voiceURI: String(voice.voiceURI || '').trim(),
        name: String(voice.name || '').trim(),
        lang: String(voice.lang || '').trim()
    };
    if (!record.voiceURI && !record.name) return;
    fixedPakistaniVoiceRecord = record;
    try {
        localStorage.setItem(fixedPakistaniVoiceLockKey, JSON.stringify(record));
    } catch (e) {}
}

function findVoiceFromLockRecord(voices, record) {
    if (!voices || !voices.length || !record) return null;
    var targetURI = String(record.voiceURI || '').trim();
    var targetName = String(record.name || '').trim();
    var targetLang = normalizeLangCode(record.lang || '');

    if (targetURI) {
        for (var i = 0; i < voices.length; i++) {
            if (String(voices[i].voiceURI || '').trim() === targetURI) {
                return voices[i];
            }
        }
    }

    if (targetName && targetLang) {
        for (var j = 0; j < voices.length; j++) {
            if (
                String(voices[j].name || '').trim() === targetName &&
                normalizeLangCode(voices[j].lang || '') === targetLang
            ) {
                return voices[j];
            }
        }
    }

    if (targetName) {
        for (var k = 0; k < voices.length; k++) {
            if (String(voices[k].name || '').trim() === targetName) {
                return voices[k];
            }
        }
    }

    return null;
}

function isDisallowedFixedVoice(voice) {
    if (!voice) return true;
    return !isPreferredSouthAsianFemaleVoice(voice);
}

function resolveFixedPakistaniGirlVoice(voices) {
    if (!voices || !voices.length) return null;
    var existingLock = loadFixedPakistaniVoiceRecord();
    var locked = findVoiceFromLockRecord(voices, existingLock);
    if (locked && !isDisallowedFixedVoice(locked)) return locked;
    if (locked && isDisallowedFixedVoice(locked)) {
        fixedPakistaniVoiceRecord = null;
        try {
            localStorage.removeItem(fixedPakistaniVoiceLockKey);
        } catch (e) {}
    }

    // Prefer a single stable feminine voice that can be reused across languages.
    var preferredNames = ['neerja', 'swara', 'meera', 'gul', 'tara', 'sana'];
    for (var i = 0; i < preferredNames.length; i++) {
        var needle = preferredNames[i];
        for (var j = 0; j < voices.length; j++) {
            var v = voices[j];
            var name = String(v.name || '').toLowerCase();
            var lang = normalizeLangCode(v.lang || '');
            if (name.indexOf(needle) !== -1 && (lang.indexOf('en-') === 0 || lang.indexOf('ur-') === 0 || lang.indexOf('hi-') === 0)) {
                persistFixedPakistaniVoiceRecord(v);
                return v;
            }
        }
    }

    var selected = choosePakistaniGirlVoice(voices);
    if (selected) {
        persistFixedPakistaniVoiceRecord(selected);
    }
    return selected;
}

function refreshFixedPakistaniGirlVoice() {
    if (!synthesis || typeof synthesis.getVoices !== 'function') {
        availableVoices = [];
        selectedVoice = null;
        return null;
    }
    availableVoices = synthesis.getVoices() || [];
    var resolved = resolveFixedPakistaniGirlVoice(availableVoices);
    if (resolved) selectedVoice = resolved;
    return selectedVoice;
}

async function ensureFixedPakistaniGirlVoice(maxWaitMs) {
    var timeoutMs = Math.max(0, Number(maxWaitMs) || 0);
    var started = Date.now();
    var voice = refreshFixedPakistaniGirlVoice();
    if (voice || timeoutMs <= 0) return voice;

    while (Date.now() - started < timeoutMs) {
        await new Promise(function (resolve) {
            setTimeout(resolve, 120);
        });
        voice = refreshFixedPakistaniGirlVoice();
        if (voice) return voice;
    }
    return voice;
}

function initVoiceSystem() {
    if (!synthesis || typeof synthesis.getVoices !== 'function') {
        setBadge('voiceStatus', 'Voice: browser speech unavailable');
        logRealtime('Browser speech synthesis is unavailable; using server/local voice bridge only.');
        return;
    }

    function selectVoiceNow() {
        selectedVoice = refreshFixedPakistaniGirlVoice();
        if (selectedVoice) {
            setBadge('voiceStatus', 'Voice: Fixed - ' + selectedVoice.name + ' (' + selectedVoice.lang + ')');
            logRealtime('Fixed Pakistani voice locked: ' + selectedVoice.name + ' [' + selectedVoice.lang + ']');
        } else {
            setBadge('voiceStatus', 'Voice: fixed mode active');
            logRealtime('No Pakistani female browser voice available to lock yet. Will keep trying.');
        }
    }

    selectVoiceNow();
    if (typeof speechSynthesis !== 'undefined') {
        speechSynthesis.onvoiceschanged = selectVoiceNow;
    }
}

function choosePakistaniGirlVoice(voices) {
    if (!voices || !voices.length) return null;

    function hasFemaleHint(nameLower) {
        return voiceNameHasAnyHint(nameLower, femaleVoiceHints);
    }

    function hasMaleHint(nameLower) {
        return isLikelyMaleVoice({ name: nameLower });
    }

    function scoreVoice(v) {
        var name = (v.name || '').toLowerCase();
        var lang = (v.lang || '').toLowerCase();
        var score = 0;

        if (name.indexOf('neerja') !== -1) score += 1900;
        if (name.indexOf('meera') !== -1) score += 1870;
        if (name.indexOf('swara') !== -1) score += 1860;
        if (name.indexOf('gul') !== -1) score += 1850;
        if (name.indexOf('tara') !== -1) score += 1850;
        if (name.indexOf('jenny') !== -1) score += 1500;
        if (name.indexOf('aria') !== -1) score += 1450;
        if (name.indexOf('ava') !== -1) score += 1300;
        if (name.indexOf('heera') !== -1 || name.indexOf('hira') !== -1) score += 1500;

        if (lang === 'en-in') score += 1200;
        if (lang === 'ur-in') score += 1150;
        if (lang === 'en-us') score += 820;
        if (lang === 'en-gb') score += 780;
        if (lang === 'en-pk') score += 820;
        if (lang === 'hi-in') score += 900;
        if (lang === 'si-lk') score += 720;

        if (
            name.indexOf('pakistan') !== -1 ||
            name.indexOf('pakistani') !== -1 ||
            name.indexOf('lahore') !== -1 ||
            name.indexOf('karachi') !== -1 ||
            name.indexOf('islamabad') !== -1
        ) {
            score += 260;
        }
        if (hasFemaleHint(name)) score += 220;
        if (hasMaleHint(name)) score -= 180;

        return score;
    }

    var ranked = voices
        .map(function (v) {
            return { voice: v, score: scoreVoice(v) };
        })
        .sort(function (a, b) {
            return b.score - a.score;
        });

    for (var r = 0; r < ranked.length; r++) {
        if (ranked[r].score < 380) break;
        if (!isDisallowedFixedVoice(ranked[r].voice)) {
            return ranked[r].voice;
        }
    }

    return null;
}

function getPreferredSpeechLang() {
    var explicit = normalizeLangCode(speechLanguagePreference);
    if (explicit && explicit !== 'auto') {
        return toSpeechLangCode(explicit);
    }
    if (selectedVoice && selectedVoice.lang) {
        var lang = selectedVoice.lang.toLowerCase();
        if (lang === 'en-pk' || lang === 'ur-pk' || lang.indexOf('ur') === 0) {
            return selectedVoice.lang;
        }
    }
    return 'en-PK';
}

function tryAlternateLocalHostForMic() {
    return false;
}

function armMicUnlockRetryOnGesture() {
    if (micUnlockRetryArmed) return;
    micUnlockRetryArmed = true;
    var unlockOnce = function () {
        document.removeEventListener('click', unlockOnce, true);
        document.removeEventListener('keydown', unlockOnce, true);
        micUnlockRetryArmed = false;
        if (!isListeningMode && recognition) {
            startVoiceInteraction({ manualStart: true }).catch(function () {});
        }
    };
    document.addEventListener('click', unlockOnce, true);
    document.addEventListener('keydown', unlockOnce, true);
}

function stopMediaTracks(stream) {
    try {
        if (!stream || typeof stream.getTracks !== 'function') return;
        var tracks = stream.getTracks();
        for (var i = 0; i < tracks.length; i++) {
            try {
                tracks[i].stop();
            } catch (e) {}
        }
    } catch (e2) {}
}

function classifyMicAccessError(error) {
    var name = String((error && (error.name || error.code)) || '').toLowerCase();
    var message = String((error && error.message) || '').toLowerCase();
    if (
        name.indexOf('notallowed') !== -1 ||
        name.indexOf('permissiondenied') !== -1 ||
        message.indexOf('permission') !== -1 ||
        message.indexOf('denied') !== -1 ||
        message.indexOf('not allowed') !== -1
    ) {
        return 'blocked';
    }
    if (
        name.indexOf('notfound') !== -1 ||
        name.indexOf('devicesnotfound') !== -1 ||
        message.indexOf('no device') !== -1 ||
        message.indexOf('not found') !== -1
    ) {
        return 'not-found';
    }
    if (
        name.indexOf('notreadable') !== -1 ||
        name.indexOf('trackstart') !== -1 ||
        name.indexOf('abort') !== -1 ||
        message.indexOf('in use') !== -1 ||
        message.indexOf('could not start') !== -1
    ) {
        return 'busy';
    }
    return 'other';
}

async function countAvailableAudioInputs() {
    try {
        if (!navigator.mediaDevices || typeof navigator.mediaDevices.enumerateDevices !== 'function') {
            return -1;
        }
        var devices = await navigator.mediaDevices.enumerateDevices();
        if (!Array.isArray(devices)) return -1;
        var count = 0;
        for (var i = 0; i < devices.length; i++) {
            if (String((devices[i] && devices[i].kind) || '') === 'audioinput') {
                count += 1;
            }
        }
        return count;
    } catch (e) {
        return -1;
    }
}

async function readMicrophonePermissionState() {
    try {
        if (!navigator.permissions || typeof navigator.permissions.query !== 'function') {
            return 'unknown';
        }
        var status = await navigator.permissions.query({ name: 'microphone' });
        var state = String((status && status.state) || '').toLowerCase();
        if (state === 'granted' || state === 'denied' || state === 'prompt') {
            return state;
        }
    } catch (e) {}
    return 'unknown';
}

function markMicBlocked(message) {
    recognitionStartErrorCount += 1;
    recognitionStartErrorAt = Date.now();
    micBlockedCooldownUntil = Date.now() + 120000;
    isListeningMode = false;
    stopRecognitionKeepAlive();
    if (!isVoicePage) {
        mainHandsFreeBooted = false;
    }
    setBadge('voiceStatus', 'Voice: microphone blocked');
    updateSiriStatusText('Microphone blocked');
    var help = 'Click browser lock/tune icon near URL -> Microphone -> Allow -> refresh page.';
    if (message) {
        showInlinePrompt(message + ' ' + help, 5200);
    } else {
        showInlinePrompt(help, 4200);
    }
    pendingVoiceStartChime = false;
    armMicUnlockRetryOnGesture();
    hideSiriWave();
    syncMicButtonState();
}

function markMicUnavailable(message, statusLabel, statusText) {
    recognitionStartErrorCount += 1;
    recognitionStartErrorAt = Date.now();
    micBlockedCooldownUntil = Date.now() + 45000;
    isListeningMode = false;
    stopRecognitionKeepAlive();
    if (!isVoicePage) {
        mainHandsFreeBooted = false;
    }
    setBadge('voiceStatus', statusLabel || 'Voice: microphone unavailable');
    updateSiriStatusText(statusText || 'Microphone unavailable');
    if (message) {
        showInlinePrompt(message, 5200);
    }
    pendingVoiceStartChime = false;
    hideSiriWave();
    syncMicButtonState();
}

function initSpeechRecognition() {
    if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
        setBadge('voiceStatus', 'Voice: unavailable in browser');
        updateSiriStatusText('Voice not supported in this browser');
        logRealtime('Speech recognition not supported in this browser. Use Chrome.');
        showInlinePrompt('Speech recognition is not supported in this browser. Please use Chrome.', 4200);
        return;
    }

    var SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    recognition = new SpeechRecognition();

    recognition.continuous = false;
    recognition.interimResults = false;
    recognition.lang = resolveRecognitionLanguage();
    recognition.maxAlternatives = 1;

    recognition.onstart = function () {
        lastRecognitionLifecycleAt = Date.now();
        recognitionStartErrorCount = 0;
        recognitionStartErrorAt = 0;
        isRecording = true;
        pendingVoiceStartChime = false;
        setBadge('voiceStatus', 'Voice: mic connected');
        updateSiriStatusText('Aiba is Listening...');
        showSiriWave(true);
        syncMicButtonState();
    };

    recognition.onspeechend = function () {
        try {
            recognition.stop();
        } catch (e) {}
    };

    recognition.onend = function () {
        lastRecognitionLifecycleAt = Date.now();
        isRecording = false;
        if (!isSpeaking) {
            setBadge('voiceStatus', isListeningMode ? 'Voice: waiting for speech' : 'Voice: standby');
        }
        syncMicButtonState();
        if (isListeningMode && !isSpeaking && !isRequestInFlight) {
            updateSiriStatusText('Aiba is Listening...');
            showSiriWave(true);
            resumeListeningQuickly();
        }
    };

    recognition.onresult = function (event) {
        lastRecognitionLifecycleAt = Date.now();
        markUserInteraction();
        var interim = '';
        var finalCandidates = [];

        for (var i = event.resultIndex; i < event.results.length; i++) {
            var result = event.results[i];
            if (!result || !result[0]) continue;
            var transcript = String(result[0].transcript || '').trim();
            if (!transcript) continue;
            if (result.isFinal) {
                finalCandidates.push({
                    text: transcript,
                    confidence: Number(result[0].confidence) || 0,
                    index: i
                });
            } else {
                interim = transcript;
            }
        }

        if (interim) {
            updateSiriStatusText('Listening: ' + interim.slice(0, 60));
        }

        if (!finalCandidates.length) return;
        // Keep exactly one final transcript to avoid duplicate mobile phrases.
        finalCandidates.sort(function (a, b) {
            if (a.index !== b.index) return b.index - a.index;
            if (a.confidence !== b.confidence) return b.confidence - a.confidence;
            return b.text.length - a.text.length;
        });

        var clean = normalizeCapturedVoiceCommand(finalCandidates[0].text);
        if (!clean) return;
        var nowResult = Date.now();
        var eventSignature = normalizeTranscriptForDedup(clean);
        if (
            eventSignature &&
            lastRecognitionEventSignature &&
            eventSignature === lastRecognitionEventSignature &&
            (nowResult - lastRecognitionEventAt) < 5000
        ) {
            logRealtime('Ignored duplicate recognition event for same final phrase.');
            return;
        }
        if (isLanguageSwitching || nowResult < languageSwitchMuteUntil) {
            return;
        }
        if (ignoreTranscriptsUntil > nowResult) {
            return;
        }
        var wakeWordResult = resolveWakeWordCommand(clean);
        if (wakeWordResult.woke) {
            wakeWordAcknowledgedAt = Date.now();
        }
        if (!wakeWordResult.accepted) {
            updateSiriStatusText('Wake word: ' + wakeWordPhrase);
            return;
        }
        if (wakeWordResult.wakeOnly) {
            var nowWake = Date.now();
            if (nowWake - wakeWordAcknowledgedAt > 1200) {
                wakeWordAcknowledgedAt = nowWake;
            }
            // Keep the mic active for faster next command when wake greeting speech is disabled.
            if (speakWakeGreetingEnabled) {
                try {
                    recognition.stop();
                } catch (e) {}
            }
            speakWakeUpGreeting(clean, wakeWordResult).catch(function () {});
            return;
        }
        clean = String(wakeWordResult.command || '').trim();
        if (!clean) return;
        if (isMostlyNumericTranscript(clean)) {
            logRealtime('Ignored numeric/noise transcript: ' + clean.slice(0, 60));
            return;
        }
        var nowTs = Date.now();
        if (isListeningMode) {
            wakeWordAcknowledgedAt = nowTs;
        }
        if (shouldIgnoreLikelyAssistantEcho(clean, nowTs)) {
            logRealtime('Ignored likely assistant echo transcript: ' + clean.slice(0, 90));
            return;
        }
        var signature = normalizeTranscriptForDedup(clean);
        var isSameLiteral = clean === lastTranscriptProcessed;
        var isSameMeaning = !!(signature && signature === lastTranscriptSignature);
        if (
            signature &&
            recentSpokenResponseSignature &&
            (nowTs - recentSpokenResponseAt) < 18000
        ) {
            var likelyReplyEcho =
                signature === recentSpokenResponseSignature ||
                (signature.length >= 5 && recentSpokenResponseSignature.indexOf(signature) !== -1) ||
                (recentSpokenResponseSignature.length >= 5 && signature.indexOf(recentSpokenResponseSignature) !== -1);
            if (likelyReplyEcho) {
                logRealtime('Ignored transcript that matches recent assistant reply echo.');
                return;
            }
        }
        var effectiveDedupMs = transcriptDedupMs;
        if (isUrduLikeText(clean)) {
            effectiveDedupMs = Math.max(effectiveDedupMs, 3000);
        }
        if (
            signature &&
            voiceCommandInProgressSignature &&
            signature === voiceCommandInProgressSignature &&
            (nowTs - voiceCommandInProgressAt) < 9000
        ) {
            logRealtime('Ignored voice transcript while same command is already in progress.');
            return;
        }
        if (
            signature &&
            lastAcceptedVoiceResultSignature &&
            signature === lastAcceptedVoiceResultSignature &&
            (nowTs - lastAcceptedVoiceResultAt) < Math.max(effectiveDedupMs, 5000)
        ) {
            return;
        }
        if ((isSameLiteral || isSameMeaning) && (nowTs - lastTranscriptProcessedAt) < effectiveDedupMs) return;
        if (!isCurrentVoiceOwner()) {
            if (!forceClaimVoiceOwnerLock()) {
                logRealtime('Ignored recognition result because this window is not active voice owner.');
                return;
            }
            logRealtime('Recovered voice lock during recognition result.');
        }

        lastRecognitionEventSignature = eventSignature;
        lastRecognitionEventAt = nowResult;
        lastTranscriptProcessed = clean;
        lastTranscriptSignature = signature;
        lastTranscriptProcessedAt = nowTs;
        lastAcceptedVoiceResultSignature = signature;
        lastAcceptedVoiceResultAt = nowTs;
        var liveSearchInput = document.getElementById('searchInput');
        if (liveSearchInput) {
            liveSearchInput.value = clean;
        }
        try {
            recognition.stop();
        } catch (e) {}
        processUserInput(clean, { fromVoice: true });
    };

    recognition.onnomatch = function () {
        lastRecognitionLifecycleAt = Date.now();
        if (!isListeningMode) return;
        // Stay quiet on idle/unclear input; keep listening without nagging.
        updateSiriStatusText('Aiba is Listening...');
    };

    recognition.onerror = function (event) {
        lastRecognitionLifecycleAt = Date.now();
        isRecording = false;
        if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
            markMicBlocked('Microphone access is blocked. Allow mic for localhost/127.0.0.1 in browser site permissions, then tap once.');
            return;
        } else if (event.error === 'no-speech' || event.error === 'nomatch') {
            setBadge('voiceStatus', 'Voice: waiting for speech');
            // User is silent; do not interrupt with startup no-speech prompts.
            updateSiriStatusText('Aiba is Listening...');
        } else {
            setBadge('voiceStatus', 'Voice error: ' + event.error);
        }
        syncMicButtonState();
        if (isListeningMode && !isSpeaking && !isRequestInFlight) {
            resumeListeningQuickly();
        }
    };
}

async function ensureMicrophonePermission(options) {
    options = options || {};
    var forcePrompt = !!options.forcePrompt;
    // Browser speech/mic APIs require a secure context.
    var host = String((window.location && window.location.hostname) || '').toLowerCase();
    var localHost = host === 'localhost' || host === '127.0.0.1';
    if (!window.isSecureContext && !localHost) {
        setBadge('voiceStatus', 'Voice: insecure context');
        updateSiriStatusText('Microphone unavailable');
        showInlinePrompt('Microphone requires HTTPS (or localhost). Open Aiba on localhost.', 7000);
        return false;
    }

    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== 'function') {
        return true;
    }

    var now = Date.now();
    if (!forcePrompt && micPrimedAt > 0 && (now - micPrimedAt) < 300000) {
        return true;
    }

    var stream = null;
    var captureError = null;
    var permissionState = 'unknown';
    var shouldCheckPermissionsApi = !forcePrompt;

    if (shouldCheckPermissionsApi) {
        try {
            if (navigator.permissions && typeof navigator.permissions.query === 'function') {
                var permissionStatus = await navigator.permissions.query({ name: 'microphone' });
                var state = String((permissionStatus && permissionStatus.state) || '').toLowerCase();
                permissionState = state || 'unknown';
                if (state === 'denied') {
                    markMicBlocked('Microphone permission is denied. Enable mic for this site, then tap again.');
                    return false;
                }
            }
        } catch (permError) {}
    }

    try {
        stream = await navigator.mediaDevices.getUserMedia({
            audio: {
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true
            }
        });
    } catch (errWithConstraints) {
        captureError = errWithConstraints;
    }

    if (!stream) {
        try {
            // Retry with plain audio request in case advanced constraints fail on this device/browser.
            stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        } catch (errPlainAudio) {
            captureError = errPlainAudio || captureError;
        }
    }

    if (stream) {
        micPrimedAt = Date.now();
        stopMediaTracks(stream);
        return true;
    }

    var micState = classifyMicAccessError(captureError);
    if (micState === 'blocked') {
        markMicBlocked('Microphone permission blocked. Allow mic for this site in browser settings, then tap once.');
        return false;
    }
    if (micState === 'not-found') {
        if (permissionState === 'unknown') {
            permissionState = await readMicrophonePermissionState();
        }
        if (permissionState === 'prompt' || permissionState === 'denied' || (permissionState === 'unknown' && localHost)) {
            markMicBlocked('Microphone access is not allowed yet for localhost/127.0.0.1. Allow it in browser site settings, then try once.');
            return false;
        }
        var audioInputCount = await countAvailableAudioInputs();
        if (audioInputCount > 0) {
            markMicUnavailable(
                'Microphone exists but browser cannot start it. Allow mic in browser + macOS privacy, then try again.',
                'Voice: microphone unavailable',
                'Microphone unavailable'
            );
            return false;
        }
        markMicUnavailable(
            'No microphone input is visible to the browser right now. First allow mic in browser site settings, then check macOS Input + Privacy.',
            'Voice: microphone unavailable',
            'Microphone unavailable'
        );
        return false;
    }
    if (micState === 'busy') {
        markMicUnavailable(
            'Microphone is busy in another app. Close other recordings/calls and try again.',
            'Voice: microphone busy',
            'Microphone busy'
        );
        return false;
    }
    markMicUnavailable('Browser microphone permission failed. Please allow mic and try again.');
    return false;
}

function startRecognitionSafe() {
    if (!recognition || isRecording || isSpeaking || isRequestInFlight || !isListeningMode) return;
    try {
        recognition.lang = resolveRecognitionLanguage();
        recognition.start();
        recognitionStartErrorCount = 0;
        recognitionStartErrorAt = 0;
    } catch (e) {
        lastRecognitionLifecycleAt = Date.now();
        recognitionStartErrorCount += 1;
        recognitionStartErrorAt = Date.now();
        var errorText = String((e && (e.name || e.message)) || '').toLowerCase();
        if (
            errorText.indexOf('notallowed') !== -1 ||
            errorText.indexOf('not allowed') !== -1 ||
            errorText.indexOf('permission') !== -1 ||
            errorText.indexOf('gesture') !== -1
        ) {
            markMicBlocked('Microphone permission blocked. Tap once and allow mic access.');
            primeMicrophonePermissionOnUiOpen();
        }
    }
}

function startRecognitionKeepAlive() {
    if (recognitionKeepAliveTimer) return;
    recognitionKeepAliveTimer = setInterval(function () {
        if (!isListeningMode) return;
        if (!recognition) return;
        if (isRecording || isSpeaking || isRequestInFlight) return;
        var now = Date.now();
        if (lastRecognitionLifecycleAt > 0 && (now - lastRecognitionLifecycleAt) < 180) return;
        startRecognitionSafe();
    }, 420);
}

function stopRecognitionKeepAlive() {
    if (!recognitionKeepAliveTimer) return;
    clearInterval(recognitionKeepAliveTimer);
    recognitionKeepAliveTimer = null;
}

function resumeListeningQuickly() {
    if (!isListeningMode) return;
    if (isSpeaking || isRequestInFlight) return;
    // A few guarded retries keep turn-taking smooth without over-triggering.
    startRecognitionSafe();
    setTimeout(startRecognitionSafe, 180);
    setTimeout(startRecognitionSafe, 520);
    setTimeout(startRecognitionSafe, 980);
}

function primeMicrophonePermissionOnUiOpen() {
    if (Date.now() < micBlockedCooldownUntil) return;
    var host = String((window.location && window.location.hostname) || '').toLowerCase();
    var localHost = host === 'localhost' || host === '127.0.0.1';
    if (!window.isSecureContext && !localHost) return;
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== 'function') return;
    if (micPrimeInFlight) return;

    var now = Date.now();
    if (micPrimedAt > 0 && (now - micPrimedAt) < 300000) return;

    micPrimeInFlight = navigator.mediaDevices.getUserMedia({ audio: true })
        .then(function (stream) {
            micPrimedAt = Date.now();
            stopMediaTracks(stream);
            return true;
        })
        .catch(function () {
            return false;
        })
        .finally(function () {
            micPrimeInFlight = null;
        });
}

function scheduleMicPrimeOnUiOpen() {
    // First request shortly after boot, then retry once window is fully foregrounded.
    setTimeout(function () {
        primeMicrophonePermissionOnUiOpen();
    }, 140);
    setTimeout(function () {
        primeMicrophonePermissionOnUiOpen();
    }, 760);
    setTimeout(function () {
        primeMicrophonePermissionOnUiOpen();
    }, 1700);

    if (micPrimeHooksAttached) return;
    micPrimeHooksAttached = true;

    var onFocusRetry = function () {
        primeMicrophonePermissionOnUiOpen();
    };
    var onVisibleRetry = function () {
        if (!document.hidden) {
            primeMicrophonePermissionOnUiOpen();
        }
    };
    window.addEventListener('focus', onFocusRetry);
    window.addEventListener('pageshow', onFocusRetry);
    document.addEventListener('visibilitychange', onVisibleRetry);
}

function requestForegroundFocus() {
    try {
        if (typeof window.focus === 'function') {
            window.focus();
        }
    } catch (e) {}
}

function scheduleForegroundFocusHints() {
    requestForegroundFocus();
    setTimeout(requestForegroundFocus, 120);
    setTimeout(requestForegroundFocus, 420);
    setTimeout(requestForegroundFocus, 980);
}

function requestAutomaticMicAccessOnMainBoot() {
    if (isVoicePage) return;
    if (mainAutoMicRequestDone) return;
    if (isListeningMode || isRecording || isSpeaking || isRequestInFlight) return;
    mainAutoMicRequestDone = true;
    micBlockedCooldownUntil = 0;
    setBadge('voiceStatus', 'Voice: awaiting mic permission');
    updateSiriStatusText('Allow microphone access in browser');
    ensureMicrophonePermission({ forcePrompt: true })
        .then(function (micReady) {
            if (!micReady) {
                mainAutoMicSettingsOpened = true;
                showInlinePrompt('Allow microphone for localhost/127.0.0.1, then tap once.', 5200);
                return;
            }
            if (isListeningMode || isRecording || isSpeaking || isRequestInFlight) return;
            if (recognition) {
                startVoiceInteraction({ manualStart: false }).catch(function () {});
            } else {
                setBadge('voiceStatus', 'Voice: mic connected');
                updateSiriStatusText('Microphone ready (speech engine unavailable)');
            }
        })
        .catch(function () {});
}

function startMicStartFallbackLoop() {
    if (micStartFallbackTimer) return;
    micStartFallbackTimer = setInterval(function () {
        if (!recognition) return;
        if (isSpeaking || isRequestInFlight) return;

        if (isListeningMode) {
            if (isRecording) return;
            var now = Date.now();
            if (lastRecognitionLifecycleAt > 0 && (now - lastRecognitionLifecycleAt) < 450) return;
            resumeListeningQuickly();
            if (recognitionStartErrorCount >= 3 && (now - recognitionStartErrorAt) < 6000) {
                primeMicrophonePermissionOnUiOpen();
            }
            return;
        }
    }, 1300);
}

function stopMicStartFallbackLoop() {
    if (!micStartFallbackTimer) return;
    clearInterval(micStartFallbackTimer);
    micStartFallbackTimer = null;
}

async function startVoiceInteraction(options) {
    options = options || {};
    var manualStart = !!options.manualStart;
    if (manualStart) {
        micBlockedCooldownUntil = 0;
    }
    pendingVoiceStartChime = false;
    if (!tryClaimVoiceOwnerLock()) {
        // User explicitly requested voice in this window; force-take ownership
        // so speech starts immediately instead of being blocked by stale lock.
        if (!forceClaimVoiceOwnerLock()) {
            isListeningMode = false;
            setBadge('voiceStatus', 'Voice: active in another window');
            updateSiriStatusText('Voice active in another window');
            showInlinePrompt('Voice is already active in another Aiba window.', 1500);
            syncMicButtonState();
            return;
        }
        logRealtime('Force-took voice lock for this window.');
    }
    startVoiceOwnerHeartbeat();
    markUserInteraction();
    initAudioContext();
    if (manualStart) {
        setBadge('voiceStatus', 'Voice: awaiting mic permission');
        updateSiriStatusText('Allow microphone access in browser');
    }
    var micReady = await ensureMicrophonePermission({ forcePrompt: manualStart });
    if (!micReady) {
        isListeningMode = false;
        stopRecognitionKeepAlive();
        stopVoiceOwnerHeartbeat();
        releaseVoiceOwnerLock();
        syncMicButtonState();
        hideSiriWave();
        return;
    }
    pendingVoiceStartChime = false;
    isListeningMode = true;
    recognitionStartErrorCount = 0;
    recognitionStartErrorAt = 0;
    // Allow immediate direct command after voice mode starts.
    // Anti-echo guard still prevents self-talk loops.
    // Always seed a wake acknowledgement at session start so first command is never dropped,
    // even if wake settings are hydrated a moment later from backend.
    wakeWordAcknowledgedAt = Date.now();
    setBadge('voiceStatus', 'Voice: connecting...');
    syncMicButtonState();
    showSiriWave(true);
    lastRecognitionLifecycleAt = 0;
    startMicStartFallbackLoop();
    startRecognitionKeepAlive();
    startRecognitionSafe();
    setTimeout(function () {
        if (!isListeningMode || isRecording || isSpeaking || isRequestInFlight) return;
        startRecognitionSafe();
        resumeListeningQuickly();
    }, 900);
    logRealtime('Voice mode ON.');
}

function stopListeningMode() {
    isListeningMode = false;
    pendingVoiceStartChime = false;
    clearOpeningSilenceFollowupWatch();
    stopRecognitionKeepAlive();
    stopVoiceOwnerHeartbeat();
    releaseVoiceOwnerLock();
    wakeWordAcknowledgedAt = 0;
    ignoreTranscriptsUntil = 0;
    lastRecognitionLifecycleAt = 0;
    requestStartedAt = 0;
    speakingStartedAt = 0;
    if (speechWatchdogTimer) {
        clearTimeout(speechWatchdogTimer);
        speechWatchdogTimer = null;
    }
    try {
        if (recognition) recognition.abort();
    } catch (e) {}
    stopRemoteTtsAudio();
    if (synthesis && typeof synthesis.cancel === 'function') {
        synthesis.cancel();
    }
    isSpeaking = false;
    setBadge('voiceStatus', 'Voice: standby');
    syncMicButtonState();
    logRealtime('Voice mode OFF.');
}

function exitVoiceExperience() {
    stopListeningMode();
    hideSiriWave();
    if (isVoicePage) {
        navigateWithIntent('index.html');
    }
}

async function handleLocalLanguageSwitch(commandText, options) {
    options = options || {};
    var target = resolveRequestedSpeechLanguage(commandText);
    if (!target) return false;

    var normalizedTarget = normalizeUiSpeechLanguage(target);
    var previousLang = normalizeUiSpeechLanguage(speechLanguagePreference);
    var changed = normalizedTarget !== previousLang;
    var shouldSpeakAck = !!options.fromVoice && !!speakLanguageSwitchAck;

    try {
        await setSpeechLanguageFromUI(normalizedTarget);
    } catch (e) {
        logRealtime('Language switch command failed: ' + ((e && e.message) || e));
        var failMessage = normalizedTarget === 'ur'
            ? 'معاف کیجیے، ابھی زبان تبدیل نہیں ہو سکی۔'
            : 'Sorry, I could not switch language right now.';
        if (shouldSpeakAck) {
            await speakText(failMessage, {
                userText: commandText,
                resumeListening: true,
                useOverlay: true,
                languageSwitchAck: true
            });
        } else {
            showInlinePrompt(failMessage, 2200);
            clearSearchInputBar();
            resetRecentVoiceTranscript(1400);
        }
        return true;
    }

    var ackText = buildLanguageSwitchAckText(normalizedTarget, !changed);
    if (shouldSpeakAck) {
        await speakText(ackText, {
            userText: commandText,
            resumeListening: true,
            useOverlay: true,
            languageSwitchAck: true
        });
    } else {
        showInlinePrompt(ackText, 2100);
        clearSearchInputBar();
        resetRecentVoiceTranscript(1200);
    }
    return true;
}

async function processUserInput(text, options) {
    options = options || {};
    text = String(text || '').trim();
    if (!text) return;
    if (options.fromVoice && !isCurrentVoiceOwner()) {
        if (!forceClaimVoiceOwnerLock()) {
            logRealtime('Ignored voice input because this window does not own active voice lock.');
            return;
        }
        logRealtime('Recovered voice lock while processing input.');
    }
    if (options.fromVoice && (isLanguageSwitching || Date.now() < languageSwitchMuteUntil)) {
        logRealtime('Ignored voice input during language switch guard.');
        showInlinePrompt('Language switched. Please say your command now.', 1200);
        return;
    }
    var isLanguageSwitchInput = isLanguageSwitchCommandText(text);
    clearOpeningSilenceFollowupWatch();
    var now = Date.now();
    recoverBusyStateIfStale(now);
    if (options.fromVoice && shouldIgnoreLikelyAssistantEcho(text, now)) {
        logRealtime('Ignored likely assistant echo command before processing: ' + text.slice(0, 90));
        return;
    }
    var commandSignature = normalizeTranscriptForDedup(text);
    if (
        options.fromVoice &&
        commandSignature &&
        lastCompletedVoiceCommandSignature &&
        commandSignature === lastCompletedVoiceCommandSignature &&
        (now - lastCompletedVoiceCommandAt) < 8000
    ) {
        logRealtime('Ignored replay of already handled voice command.');
        return;
    }
    if (options.fromVoice && commandSignature && hasRecentlyHandledVoiceCommand(commandSignature, now)) {
        logRealtime('Ignored recently handled voice command in long dedup window.');
        return;
    }
    if (
        options.fromVoice &&
        commandSignature &&
        recentVoiceCommandSignature &&
        commandSignature === recentVoiceCommandSignature &&
        (now - recentVoiceCommandAt) < 2200
    ) {
        logRealtime('Ignored repeated voice command in duplicate guard window.');
        return;
    }
    if (
        options.fromVoice &&
        commandSignature &&
        voiceCommandInProgressSignature &&
        commandSignature === voiceCommandInProgressSignature &&
        (now - voiceCommandInProgressAt) < 9000
    ) {
        logRealtime('Ignored duplicate voice command while same command is still in progress.');
        return;
    }

    if (isRequestInFlight || isSpeaking) {
        if (options.fromVoice) {
            if (!isExplicitVoiceInterruptCommand(text)) {
                logRealtime('Ignored voice input while assistant is busy to prevent duplicate playback.');
                return;
            }
            if (isSpeaking) stopAssistantSpeechNow();
            if (isRequestInFlight) invalidatePendingAssistantResponse('interrupted by explicit stop command');
            if (isRequestInFlight || isSpeaking) return;
        } else {
            logRealtime('Ignored input while Aiba is busy.');
            showInlinePrompt('Aiba is finishing the previous reply. Please try in a moment.', 1200);
            return;
        }
    }

    if (isLanguageSwitchInput) {
        var handled = await handleLocalLanguageSwitch(text, options);
        if (handled) {
            markUserInteraction();
            return;
        }
    }

    markUserInteraction();
    isRequestInFlight = true;
    requestStartedAt = Date.now();
    var requestSerial = ++requestSerialCounter;
    if (options.fromVoice && commandSignature) {
        recentVoiceCommandSignature = commandSignature;
        recentVoiceCommandAt = now;
        voiceCommandInProgressSignature = commandSignature;
        voiceCommandInProgressAt = now;
    }

    showSiriWave(false);
    updateSiriStatusText('Aiba is Thinking...');
    clearSearchInputBar();

    var startedAt = performance.now();
    var responseText = '';

    var requestText = text;
    var looksLikeDirectCommand = /^(open|set|play|pause|stop|weather|time|date|alarm|timer|remind|call|send|search|translate|convert)\b/i.test(text);
    if (!memoryModeEnabled && !looksLikeDirectCommand && !isLanguageSwitchInput) {
        requestText = text + '\n\n[Privacy mode: do not store or recall long-term memory for this reply.]';
    }

    var turnTimeoutMs = options.fromVoice
        ? Math.max(6000, Math.min(responseRequestTimeoutMs, voiceResponseRequestTimeoutMs))
        : responseRequestTimeoutMs;
    try {
        responseText = await requestResponseWithTimeout(requestText, turnTimeoutMs, {
            voiceMode: !!options.fromVoice
        });
    } catch (e) {
        if (String((e && e.message) || e).toLowerCase().indexOf('timed out') !== -1) {
            responseText = 'I took too long to respond. Please try again.';
        } else {
            responseText = 'I hit an error while processing that. Please try again.';
        }
        logRealtime('Backend error: ' + e.message);
    }

    if (requestSerial !== requestSerialCounter) {
        isRequestInFlight = false;
        requestStartedAt = 0;
        logRealtime('Skipped stale response after language/state change.');
        clearSearchInputBar();
        if (options.fromVoice && commandSignature) clearVoiceCommandInProgress(commandSignature);
        return;
    }

    responseText = sanitizeForSpeech(responseText);
    responseText = collapseRepeatedSpeechPhrases(responseText);
    responseText = applyResponseLengthMode(responseText);
    loadVoiceSettings().catch(function (e2) {
        logRealtime('Voice settings refresh failed: ' + e2.message);
    });
    hydrateSettingsLlmInfo().catch(function () {});

    var elapsed = Math.round(performance.now() - startedAt);
    setBadge('latencyStatus', 'Latency: ' + elapsed + 'ms');
    logRealtime('User: ' + text + '\nAiba: ' + (responseText || '(empty response)'));

    isRequestInFlight = false;
    requestStartedAt = 0;

    if (!responseText || !responseText.trim()) {
        responseText = 'I could not generate a complete reply just now. Please try again.';
    }

    if (requestSerial !== requestSerialCounter) {
        logRealtime('Skipped stale response before speech phase.');
        clearSearchInputBar();
        if (options.fromVoice && commandSignature) clearVoiceCommandInProgress(commandSignature);
        return;
    }

    var responseSignature = normalizeTranscriptForDedup(responseText);
    var shouldArmPostOpenSilence = shouldArmOpeningSilenceFollowup(responseText);
    var nowBeforeSpeak = Date.now();
    var repeatedResponseTooSoon = (
        options.fromVoice &&
        responseSignature &&
        recentSpokenResponseSignature &&
        responseSignature === recentSpokenResponseSignature &&
        (nowBeforeSpeak - recentSpokenResponseAt) < 18000
    );
    var repeatedTurnTooSoon = (
        options.fromVoice &&
        commandSignature &&
        responseSignature &&
        recentSpokenResponseSignature &&
        responseSignature === recentSpokenResponseSignature &&
        commandSignature === recentSpokenResponseCommandSignature &&
        (nowBeforeSpeak - recentSpokenResponseAt) < 8000
    );
    if (repeatedResponseTooSoon || repeatedTurnTooSoon) {
        logRealtime('Skipped duplicate assistant speech output.');
        if (options.fromVoice && commandSignature) {
            rememberHandledVoiceCommand(commandSignature, nowBeforeSpeak);
        }
        ignoreTranscriptsUntil = Math.max(ignoreTranscriptsUntil, Date.now() + 5000);
        clearSearchInputBar();
        if (options.fromVoice && commandSignature) clearVoiceCommandInProgress(commandSignature);
        if (isListeningMode) setTimeout(resumeListeningQuickly, 100);
        return;
    }
    try {
        await speakText(responseText, {
            userText: text,
            resumeListening: !!options.fromVoice || isListeningMode,
            useOverlay: true,
            languageSwitchAck: isLanguageSwitchInput
        });
        recentSpokenResponseSignature = responseSignature;
        recentSpokenResponseAt = Date.now();
        recentSpokenResponseCommandSignature = options.fromVoice ? commandSignature : '';
        if (shouldArmPostOpenSilence) {
            armOpeningSilenceFollowupWatch();
        }
        if (options.fromVoice && commandSignature) {
            lastCompletedVoiceCommandSignature = commandSignature;
            lastCompletedVoiceCommandAt = Date.now();
            rememberHandledVoiceCommand(commandSignature, lastCompletedVoiceCommandAt);
        }
    } catch (speakErr) {
        isSpeaking = false;
        speakingStartedAt = 0;
        if (speechWatchdogTimer) {
            clearTimeout(speechWatchdogTimer);
            speechWatchdogTimer = null;
        }
        logRealtime('Speech output recovered from error: ' + ((speakErr && speakErr.message) || speakErr));
        clearSearchInputBar();
        if (isListeningMode) {
            resumeListeningQuickly();
        }
    }
    if (options.fromVoice && commandSignature) {
        clearVoiceCommandInProgress(commandSignature);
    }
}

function finishSpeechCycle(cfg) {
    cfg = cfg || {};
    var useOverlay = cfg.useOverlay !== false;
    if (speakingVisualSyncTimer) {
        clearInterval(speakingVisualSyncTimer);
        speakingVisualSyncTimer = null;
    }
    isSpeaking = false;
    speakingStartedAt = 0;
    lastAssistantSpeechFinishedAt = Date.now();
    // Tail mute to avoid assistant self-echo loops getting re-captured as user speech.
    var cooldownMs = 2200;
    if (cfg.wakeGreeting) cooldownMs = 1000;
    else if (lastAssistantWasLanguageSwitch) cooldownMs = 1500;
    else if (lastAssistantSpeechLangRoot === 'ur') cooldownMs = 2600;
    if (localBridgeAssumedPlaybackUntil > 0) {
        var remainingBridgeMuteMs = localBridgeAssumedPlaybackUntil - Date.now();
        if (remainingBridgeMuteMs > 0) {
            cooldownMs = Math.max(cooldownMs, remainingBridgeMuteMs);
        }
        localBridgeAssumedPlaybackUntil = 0;
    }
    ignoreTranscriptsUntil = Date.now() + cooldownMs;
    lastAssistantWasLanguageSwitch = false;
    // Keep a short dedup guard to prevent immediate replay of the same old command.
    lastTranscriptProcessedAt = Date.now();
    clearSearchInputBar();
    if (speechWatchdogTimer) {
        clearTimeout(speechWatchdogTimer);
        speechWatchdogTimer = null;
    }
    markUserInteraction();
    syncMicButtonState();
    if (cfg.resumeListening && isListeningMode) {
        setBadge('voiceStatus', 'Voice: waiting for speech');
        if (useOverlay || isVoicePage) {
            showSiriWave(true);
            setResponseSunState('listening');
            updateSiriStatusText('Aiba is Listening...');
        }
        setTimeout(resumeListeningQuickly, 120);
    } else {
        if (useOverlay || isVoicePage) {
            updateSiriStatusText('Aiba is Ready');
            setResponseSunState('thinking');
        }
    }
}

function stopRemoteTtsAudio() {
    if (remoteTtsSourceNode) {
        try {
            remoteTtsSourceNode.onended = null;
        } catch (e) {}
        try {
            remoteTtsSourceNode.stop(0);
        } catch (e) {}
        try {
            remoteTtsSourceNode.disconnect();
        } catch (e) {}
    }
    if (remoteTtsGainNode) {
        try {
            remoteTtsGainNode.disconnect();
        } catch (e) {}
    }
    remoteTtsSourceNode = null;
    remoteTtsGainNode = null;

    if (!remoteTtsAudio) return;
    try {
        remoteTtsAudio.pause();
    } catch (e) {}
    try {
        if (remoteTtsAudio._blobUrl) {
            URL.revokeObjectURL(remoteTtsAudio._blobUrl);
        }
    } catch (e) {}
    remoteTtsAudio = null;
}

async function playRemoteTtsWithAudioContext(blob) {
    var ctx = initAudioContext();
    if (!ctx) return false;
    if (ctx.state === 'suspended') {
        try {
            await ctx.resume();
        } catch (e) {
            return false;
        }
    }
    try {
        var bytes = await blob.arrayBuffer();
        var decodeInput = bytes.slice ? bytes.slice(0) : bytes;
        var audioBuffer = await ctx.decodeAudioData(decodeInput);
        if (!audioBuffer) return false;

        stopRemoteTtsAudio();
        var source = ctx.createBufferSource();
        var gainNode = ctx.createGain();

        source.buffer = audioBuffer;
        source.playbackRate.value = Math.max(0.75, Math.min(1.35, Number(speechSettings.rate) || 1.0));
        gainNode.gain.value = Math.max(0.0, Math.min(2.0, Number(speechSettings.volume) || 1.0));

        source.connect(gainNode);
        gainNode.connect(ctx.destination);

        remoteTtsSourceNode = source;
        remoteTtsGainNode = gainNode;

        await new Promise(function (resolve, reject) {
            var settled = false;
            source.onended = function () {
                if (settled) return;
                settled = true;
                resolve();
            };
            try {
                source.start(0);
            } catch (e) {
                if (settled) return;
                settled = true;
                reject(e);
            }
        });
        stopRemoteTtsAudio();
        return true;
    } catch (e) {
        stopRemoteTtsAudio();
        return false;
    }
}

function buildEdgeProsody(rate, pitch, volume) {
    var safeRate = Math.max(0.7, Math.min(1.4, Number(rate) || 1.0));
    var safePitch = Math.max(0.7, Math.min(1.4, Number(pitch) || 1.0));
    var safeVolume = Math.max(0.0, Math.min(1.0, Number(volume) || 1.0));
    var ratePercent = Math.round((safeRate - 1.0) * 100);
    var pitchHz = Math.round((safePitch - 1.0) * 45);
    var volumePercent = Math.round((safeVolume - 1.0) * 100);
    return {
        rate: (ratePercent >= 0 ? '+' : '') + ratePercent + '%',
        pitch: (pitchHz >= 0 ? '+' : '') + pitchHz + 'Hz',
        volume: (volumePercent >= 0 ? '+' : '') + volumePercent + '%'
    };
}

function estimateSpeechDurationMs(text, minMs, maxMs, perCharMs, tailMs) {
    var clean = String(text || '').trim();
    var chars = clean.length;
    var base = (chars * Math.max(20, Number(perCharMs) || 60)) + Math.max(1200, Number(tailMs) || 4000);
    var bounded = Math.max(Number(minMs) || 8000, Math.min(Number(maxMs) || 60000, base));
    return Math.round(bounded);
}

function chooseServerTtsVoiceForLang(targetLang) {
    var root = getLangRoot(targetLang);
    if (root === 'ur') return fixedPakistaniUrduServerVoice;
    return fixedPakistaniServerVoice;
}

function prewarmServerTtsSilently() {
    if (ttsWarmupAttempted) return;
    ttsWarmupAttempted = true;
    setTimeout(async function () {
        try {
            var warmLang = getPreferredSpeechLang();
            var warmVoice = chooseServerTtsVoiceForLang(warmLang);
            var res = await fetchApiWithTimeout('/api/tts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    text: 'Ready.',
                    language: warmLang,
                    voice: warmVoice,
                    rate: '+0%',
                    pitch: '+0Hz',
                    volume: '+0%'
                })
            }, 4500);
            if (!res.ok) return;
            await res.arrayBuffer().catch(function () {});
            logRealtime('Voice pipeline prewarmed.');
        } catch (e) {}
    }, 520);
}

async function speakWithPakistaniServerTTS(text, targetLang) {
    try {
        normalizeNaturalSpeechSettings();
        var effectivePitch = strictSingleSouthAsianGirlVoice ? 1.0 : speechSettings.pitch;
        var prosody = buildEdgeProsody(speechSettings.rate, effectivePitch, speechSettings.volume);
        var serverVoice = chooseServerTtsVoiceForLang(targetLang);
        var ttsTimeoutMs = estimateSpeechDurationMs(text, 7000, 50000, 52, 5200);
        var res = await fetchApiWithTimeout('/api/tts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                text: text,
                language: targetLang,
                voice: serverVoice,
                rate: prosody.rate,
                pitch: prosody.pitch,
                volume: prosody.volume
            })
        }, ttsTimeoutMs);
        if (!res.ok) {
            var detail = await res.text().catch(function () { return ''; });
            throw new Error('status ' + res.status + (detail ? (': ' + detail.slice(0, 120)) : ''));
        }
        if (strictSingleSouthAsianGirlVoice) {
            var usedVoice = String(res.headers.get('X-Aiba-TTS-Voice') || '').trim();
            if (usedVoice) {
                if (getLangRoot(targetLang) === 'ur') {
                    if (!isLikelyUrduVoiceName(usedVoice) || isLikelyMaleVoice({ name: usedVoice })) {
                        throw new Error('Urdu server voice rejected: ' + usedVoice);
                    }
                } else if (usedVoice !== serverVoice) {
                    throw new Error('voice mismatch from server: expected ' + serverVoice + ' got ' + usedVoice);
                }
            }
        }
        var blob = await res.blob();
        if (!blob || !blob.size) {
            throw new Error('no audio payload');
        }

        stopRemoteTtsAudio();
        var blobUrl = URL.createObjectURL(blob);
        var audio = new Audio(blobUrl);
        audio._blobUrl = blobUrl;
        audio.playbackRate = Math.max(0.88, Math.min(1.15, speechSettings.rate));
        if ('preservesPitch' in audio) audio.preservesPitch = true;
        if ('webkitPreservesPitch' in audio) audio.webkitPreservesPitch = true;
        audio.volume = speechSettings.volume;
        remoteTtsAudio = audio;

        logRealtime('Speaking with neural voice (' + serverVoice + ').');
        try {
            await new Promise(function (resolve, reject) {
                var settled = false;
                var playbackStarted = false;
                var startGuardTimer = null;
                var hardStopTimer = null;

                function clearPlaybackTimers() {
                    if (startGuardTimer) {
                        clearTimeout(startGuardTimer);
                        startGuardTimer = null;
                    }
                    if (hardStopTimer) {
                        clearTimeout(hardStopTimer);
                        hardStopTimer = null;
                    }
                }

                function settleReject(err) {
                    if (settled) return;
                    settled = true;
                    clearPlaybackTimers();
                    reject(err || new Error('audio playback failed'));
                }

                function settleResolve() {
                    if (settled) return;
                    settled = true;
                    clearPlaybackTimers();
                    resolve();
                }

                function markPlaybackStarted() {
                    playbackStarted = true;
                    if (startGuardTimer) {
                        clearTimeout(startGuardTimer);
                        startGuardTimer = null;
                    }
                }

                audio.onplay = markPlaybackStarted;
                audio.onplaying = markPlaybackStarted;
                audio.onended = settleResolve;
                audio.onerror = function () {
                    settleReject(new Error('audio playback failed'));
                };
                var playPromise = audio.play();
                if (playPromise && typeof playPromise.then === 'function') {
                    playPromise.then(markPlaybackStarted);
                    playPromise.catch(function (err) {
                        settleReject(err || new Error('audio playback rejected'));
                    });
                }

                // Autoplay-policy guard: do not hang waiting for a user click.
                startGuardTimer = setTimeout(function () {
                    if (playbackStarted || settled) return;
                    settleReject(new Error('audio playback did not start (autoplay/gesture guard)'));
                }, 3200);

                // Safety: never keep a turn blocked if an end event is missed.
                hardStopTimer = setTimeout(function () {
                    if (settled) return;
                    settleReject(new Error('audio playback timeout'));
                }, estimateSpeechDurationMs(text, 9000, 70000, 62, 5200));
            });
            stopRemoteTtsAudio();
            return true;
        } catch (playErr) {
            stopRemoteTtsAudio();
            var contextPlaybackOk = await playRemoteTtsWithAudioContext(blob);
            if (contextPlaybackOk) {
                logRealtime('Speaking with neural voice (' + serverVoice + ') via WebAudio fallback.');
                return true;
            }
            var playErrText = String((playErr && playErr.message) || playErr || '').toLowerCase();
            if (
                playErrText.indexOf('autoplay') !== -1 ||
                playErrText.indexOf('gesture') !== -1 ||
                playErrText.indexOf('notallowed') !== -1 ||
                playErrText.indexOf('not allowed') !== -1 ||
                playErrText.indexOf('rejected') !== -1
            ) {
                browserPlaybackNeedsUserGesture = true;
                logRealtime('Detected browser playback gesture gate; preferring local speech bridge.');
            }
            throw playErr;
        }
    } catch (e) {
        stopRemoteTtsAudio();
        logRealtime('Pakistani server TTS unavailable: ' + e.message);
        return false;
    }
}

async function speakWithLocalBridge(text, targetLang) {
    if (!preferLocalSpeechBridge) {
        return false;
    }
    var targetRoot = getLangRoot(targetLang);
    // Urdu neural+playback can legitimately take longer; avoid false timeout
    // that causes fallback overlap and "broken" double voice.
    var localBridgeTurnTimeoutMs = targetRoot === 'ur'
        ? estimateSpeechDurationMs(text, 22000, 90000, 92, 6200)
        : estimateSpeechDurationMs(text, 14000, 70000, 74, 4200);
    var asyncPlaybackMuteMs = targetRoot === 'ur'
        ? estimateSpeechDurationMs(text, 2800, 16000, 50, 1300)
        : estimateSpeechDurationMs(text, 1800, 10000, 36, 900);

    function describeLocalVoiceWarning(voiceName) {
        if (!strictSingleSouthAsianGirlVoice) return '';
        var usedVoice = String(voiceName || '').trim();
        if (!usedVoice) return '';
        if (isLikelyMaleVoice({ name: usedVoice })) {
            return 'local bridge returned likely male voice: ' + usedVoice;
        }
        if (getLangRoot(targetLang) === 'ur' && !isLikelyUrduVoiceName(usedVoice)) {
            return 'local bridge returned non-Urdu voice for Urdu turn: ' + usedVoice;
        }
        return '';
    }

    async function speakWithDirectEelBridge() {
        var timeoutHit = false;
        var timeoutId = null;
        try {
            if (!window.eel || typeof eel.speak_local_bridge !== 'function') {
                throw new Error('eel speech bridge is not available');
            }
            var payload = await Promise.race([
                eel.speak_local_bridge(text, targetLang)(),
                new Promise(function (_, reject) {
                    timeoutId = setTimeout(function () {
                        timeoutHit = true;
                        reject(new Error('eel speech bridge timeout'));
                    }, localBridgeTurnTimeoutMs);
                })
            ]);
            if (timeoutId) {
                clearTimeout(timeoutId);
                timeoutId = null;
            }
            if (!payload || !payload.ok) {
                throw new Error((payload && payload.error) || 'local speech failed');
            }
            var asyncPlayback = !!(payload && payload.async_playback);
            if (asyncPlayback) {
                // Backend returned before playback completion; extend mic mute to avoid self-echo.
                localBridgeAssumedPlaybackUntil = Date.now() + asyncPlaybackMuteMs;
            }
            var directVoiceWarning = describeLocalVoiceWarning(payload.voice || '');
            if (directVoiceWarning) {
                // Do not fallback after playback; fallback would speak the same reply twice.
                logRealtime(directVoiceWarning + '. Keeping single-playback lock.');
            }
            logRealtime('Speaking via direct eel bridge (' + (payload.engine || 'system') + ').');
            return { ok: true, skipFallback: true };
        } catch (eelErr) {
            if (timeoutId) clearTimeout(timeoutId);
            var message = String((eelErr && eelErr.message) || eelErr || '');
            var timeoutLike = timeoutHit || /timeout/i.test(message);
            if (timeoutLike) {
                logRealtime('Direct eel speech bridge timed out; continuing fallback voice path.');
                return { ok: false, skipFallback: false };
            }
            logRealtime('Direct eel speech bridge unavailable: ' + message);
            return { ok: false, skipFallback: false };
        }
    }

    if (preferDirectEelSpeechBridge) {
        var directBridgeResult = await speakWithDirectEelBridge();
        if (directBridgeResult.ok) {
            return true;
        }
        if (directBridgeResult.skipFallback) {
            return true;
        }
    }

    try {
        var localBridgeTimeoutMs = localBridgeTurnTimeoutMs;
        var res = await fetchApiWithTimeout('/api/speak-local', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                text: text,
                language: targetLang
            })
        }, localBridgeTimeoutMs);

        if (!res.ok) {
            var detail = await res.text().catch(function () { return ''; });
            throw new Error('status ' + res.status + (detail ? (': ' + detail.slice(0, 120)) : ''));
        }

        var payload = await res.json().catch(function () { return {}; });
        if (!payload.ok) {
            throw new Error(payload.error || 'local speech failed');
        }
        var asyncPlayback = !!(payload && payload.async_playback);
        if (asyncPlayback) {
            // Backend returned before playback completion; extend mic mute to avoid self-echo.
            localBridgeAssumedPlaybackUntil = Date.now() + asyncPlaybackMuteMs;
        }
        var httpVoiceWarning = describeLocalVoiceWarning(payload.voice || '');
        if (httpVoiceWarning) {
            // Playback already completed on backend; never force a second playback path.
            logRealtime(httpVoiceWarning + '. Keeping single-playback lock.');
        }

        logRealtime('Speaking via local bridge (' + (payload.engine || 'system') + ').');
        return true;
    } catch (e) {
        var message = String((e && e.message) || e || '');
        var lowered = message.toLowerCase();
        var timeoutLike =
            (e && String(e.name || '').toLowerCase() === 'aborterror') ||
            lowered.indexOf('timed out') !== -1 ||
            lowered.indexOf('timeout') !== -1 ||
            lowered.indexOf('aborted') !== -1 ||
            lowered.indexOf('abort') !== -1;
        if (timeoutLike) {
            logRealtime('Local speech bridge (HTTP) timed out; continuing fallback voice path.');
            return false;
        }
        logRealtime('Local speech bridge (HTTP) unavailable: ' + message);
        return false;
    }
}

async function speakWithBrowserSynthesis(text, targetLang, safeFinishSpeechCycle) {
    if (!synthesis || typeof synthesis.speak !== 'function' || typeof SpeechSynthesisUtterance !== 'function') {
        return false;
    }

    var lockedVoice = await ensureFixedPakistaniGirlVoice(1400);
    var utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = targetLang;
    var chosenVoice = null;

    if (lockedVoice && !isDisallowedFixedVoice(lockedVoice)) {
        chosenVoice = lockedVoice;
        utterance.voice = chosenVoice;
        utterance.lang = chosenVoice.lang || targetLang;
    } else if (selectedVoice && !isDisallowedFixedVoice(selectedVoice)) {
        chosenVoice = selectedVoice;
        utterance.voice = selectedVoice;
        utterance.lang = selectedVoice.lang || targetLang;
    } else {
        var langVoice = findVoiceForLanguage(targetLang);
        if (langVoice && !isDisallowedFixedVoice(langVoice)) {
            utterance.voice = langVoice;
            chosenVoice = langVoice;
        } else {
            var voicesPool = availableVoices.length
                ? availableVoices
                : ((synthesis && typeof synthesis.getVoices === 'function') ? synthesis.getVoices() : []);
            var backupVoice =
                choosePakistaniGirlVoice(voicesPool) ||
                findFirstAllowedVoice(voicesPool) ||
                findAnyNonMaleVoice(voicesPool);
            if (backupVoice) {
                utterance.voice = backupVoice;
                utterance.lang = backupVoice.lang || targetLang;
                chosenVoice = backupVoice;
            }
        }
    }

    if (!chosenVoice) {
        logRealtime('No preferred female browser voice available; using browser default voice.');
    } else {
        logRealtime(
            'Speaking in ' +
            (utterance.lang || targetLang) +
            (' with ' + chosenVoice.name + ' [' + chosenVoice.lang + ']')
        );
    }

    utterance.rate = Math.max(0.88, Math.min(1.15, speechSettings.rate));
    utterance.pitch = Math.max(0.9, Math.min(1.25, speechSettings.pitch));
    utterance.volume = speechSettings.volume;

    return await new Promise(function (resolve) {
        var settled = false;
        var activityPollTimer = null;
        var guardTimer = null;
        var speechStarted = false;
        var silentTicks = 0;

        function clearSpeechMonitors() {
            if (activityPollTimer) {
                clearInterval(activityPollTimer);
                activityPollTimer = null;
            }
            if (guardTimer) {
                clearTimeout(guardTimer);
                guardTimer = null;
            }
        }

        function settle(ok) {
            if (settled) return;
            settled = true;
            clearSpeechMonitors();
            resolve(!!ok);
        }

        function settleSuccess() {
            if (settled) return;
            safeFinishSpeechCycle();
            settle(true);
        }

        utterance.onend = function () {
            settleSuccess();
        };
        utterance.onerror = function () {
            settle(false);
        };

        try {
            synthesis.speak(utterance);
        } catch (speakErr) {
            logRealtime('Browser speech failed, recovering: ' + ((speakErr && speakErr.message) || speakErr));
            settle(false);
            return;
        }

        // Some browsers occasionally miss `onend`; recover by tracking speech activity.
        activityPollTimer = setInterval(function () {
            if (settled) return;
            var active = false;
            try {
                active = !!(synthesis && (synthesis.speaking || synthesis.pending));
            } catch (e) {
                active = false;
            }

            if (active) {
                speechStarted = true;
                silentTicks = 0;
                return;
            }

            if (!speechStarted) return;
            silentTicks += 1;
            if (silentTicks >= 4) {
                logRealtime('Browser speech end recovered via activity poll.');
                settleSuccess();
            }
        }, 140);

        var expectedSpeechMs = Math.min(42000, Math.max(5000, (String(text || '').trim().length * 70) + 1800));
        guardTimer = setTimeout(function () {
            if (settled) return;
            var active = false;
            try {
                active = !!(synthesis && (synthesis.speaking || synthesis.pending));
            } catch (e) {
                active = false;
            }
            if (!active && speechStarted) {
                logRealtime('Browser speech end recovered via guard timer.');
                settleSuccess();
                return;
            }
            if (!speechStarted) {
                settle(false);
            }
        }, expectedSpeechMs);
    });
}

async function speakText(text, cfg) {
    cfg = cfg || {};
    var useOverlay = cfg.useOverlay !== false;
    var finished = false;
    if (speechWatchdogTimer) {
        clearTimeout(speechWatchdogTimer);
        speechWatchdogTimer = null;
    }
    function safeFinishSpeechCycle() {
        if (finished) return;
        finished = true;
        if (speechWatchdogTimer) {
            clearTimeout(speechWatchdogTimer);
            speechWatchdogTimer = null;
        }
        finishSpeechCycle(cfg);
    }

    function finishAfterLocalBridgeIfNeeded() {
        var remainingMs = Number(localBridgeAssumedPlaybackUntil || 0) - Date.now();
        if (!Number.isFinite(remainingMs) || remainingMs <= 180) {
            return false;
        }
        var waitMs = Math.max(180, Math.min(remainingMs + 40, 16000));
        logRealtime('Holding speaking animation for local playback (~' + Math.round(waitMs) + 'ms).');
        setTimeout(function () {
            safeFinishSpeechCycle();
        }, waitMs);
        return true;
    }

    stopRemoteTtsAudio();
    if (synthesis && typeof synthesis.cancel === 'function') {
        synthesis.cancel();
    }
    isSpeaking = true;
    speakingStartedAt = Date.now();
    syncMicButtonState();
    if (speakingVisualSyncTimer) {
        clearInterval(speakingVisualSyncTimer);
        speakingVisualSyncTimer = null;
    }
    if (useOverlay || isVoicePage) {
        showSiriWave(false);
        setResponseSunState('speaking');
        updateSiriStatusText('Aiba is Speaking...');
    } else {
        hideSiriWave();
    }

    try {
        var spokenText = collapseRepeatedSpeechPhrases(sanitizeForSpeech(text));
        if (!spokenText) {
            spokenText = 'I am here.';
        }
        var speakNowTs = Date.now();
        var speakSignature = normalizeTranscriptForDedup(spokenText);
        if (
            speakSignature &&
            recentSpokenResponseSignature &&
            speakSignature === recentSpokenResponseSignature &&
            (speakNowTs - recentSpokenResponseAt) < 18000
        ) {
            logRealtime('Prevented immediate duplicate speech playback.');
            safeFinishSpeechCycle();
            return;
        }
        lastAssistantWasLanguageSwitch = !!cfg.languageSwitchAck;
        lastAssistantSpeechSignature = speakSignature;
        var watchdogMs = Math.min(95000, Math.max(14000, 6500 + (spokenText.length * 95)));
        speechWatchdogTimer = setTimeout(function () {
            logRealtime('Speech watchdog fired. Recovering voice pipeline.');
            stopRemoteTtsAudio();
            if (synthesis && typeof synthesis.cancel === 'function') {
                try {
                    synthesis.cancel();
                } catch (e) {}
            }
            safeFinishSpeechCycle();
        }, watchdogMs);

        var targetLang = resolveSpeechLangForTurn(spokenText, cfg.userText || '');
        lastAssistantSpeechLangRoot = getLangRoot(targetLang) || 'en';
        if (preferBrowserSpeechFirst) {
            var browserFirstOk = await speakWithBrowserSynthesis(spokenText, targetLang, safeFinishSpeechCycle);
            if (browserFirstOk) {
                return;
            }
            logRealtime('Browser-first speech path failed, trying backend TTS paths.');
        }
        if (strictSingleSouthAsianGirlVoice) {
            var strictRoot = getLangRoot(targetLang);
            if (strictRoot === 'en') {
                // English: prefer neural server voice first for clean "real" sound.
                var strictServerTtsOk = await speakWithPakistaniServerTTS(spokenText, targetLang);
                if (strictServerTtsOk) {
                    safeFinishSpeechCycle();
                    return;
                }
                // English fallback intentionally avoids local bridge to prevent
                // broken/double playback from unstable local voice engines.
                setBadge('voiceStatus', 'Voice: browser female fallback');
                logRealtime('Single voice lock (English): server TTS unavailable, using browser fallback.');
            } else {
                // Keep Urdu/non-English routing unchanged.
                var strictLocalBridgeOk = await speakWithLocalBridge(spokenText, targetLang);
                if (strictLocalBridgeOk) {
                    logRealtime('Single voice lock: speaking with local female voice bridge.');
                    if (finishAfterLocalBridgeIfNeeded()) {
                        return;
                    }
                    safeFinishSpeechCycle();
                    return;
                }
                var strictServerTtsOk = await speakWithPakistaniServerTTS(spokenText, targetLang);
                if (strictServerTtsOk) {
                    safeFinishSpeechCycle();
                    return;
                }
            }
            setBadge('voiceStatus', 'Voice: browser female fallback');
            logRealtime('Single voice lock active: backend TTS unavailable, trying browser female fallback.');
        } else {
            var localBridgeOk = false;
            var serverTtsOk = false;
            localBridgeOk = await speakWithLocalBridge(spokenText, targetLang);
            if (localBridgeOk) {
                if (finishAfterLocalBridgeIfNeeded()) {
                    return;
                }
                safeFinishSpeechCycle();
                return;
            }
            serverTtsOk = await speakWithPakistaniServerTTS(spokenText, targetLang);
            if (serverTtsOk) {
                safeFinishSpeechCycle();
                return;
            }
        }

        if (browserPlaybackNeedsUserGesture) {
            logRealtime('Skipping browser fallback because gesture gate is active.');
            showInlinePrompt('Continuing hands-free mode. Please speak again.', 1700);
            safeFinishSpeechCycle();
            return;
        }

        // Final fallback to browser synthesis if backend paths are unavailable.
        var browserFallbackOk = await speakWithBrowserSynthesis(spokenText, targetLang, safeFinishSpeechCycle);
        if (browserFallbackOk) return;
        logRealtime('Browser speech synthesis unavailable for fallback speech.');
        showInlinePrompt('Voice output unavailable right now. Please speak again in a moment.', 3200);
        safeFinishSpeechCycle();
    } catch (e) {
        logRealtime('Speech pipeline recovered from error: ' + ((e && e.message) || e));
        safeFinishSpeechCycle();
    }
}

function startIdleWatcher() {
    setInterval(async function () {
        var now = Date.now();
        var handledOpeningFollowup = await maybeTriggerOpeningSilenceFollowup(now);
        if (handledOpeningFollowup) return;

        if (!enableIdleProactivePrompts) return;
        if (!isVoicePage || !isListeningMode) return;

        var silentFor = now - lastUserInteractionTs;
        var cooldown = now - lastProactiveTs;

        if (silentFor < idleSilenceMs) return;
        if (cooldown < proactiveCooldownMs) return;
        if (isSpeaking || isRecording || isRequestInFlight) return;

        lastProactiveTs = now;
        var proactive = '';
        try {
            if (window.eel && typeof eel.get_proactive_message === 'function') {
                proactive = await eel.get_proactive_message()();
            } else {
                var proactiveRes = await fetchApiWithTimeout('/api/proactive', null, 5000);
                if (proactiveRes.ok) {
                    var proactivePayload = await proactiveRes.json().catch(function () { return {}; });
                    proactive = String(proactivePayload.message || '').trim();
                }
            }
        } catch (e) {
            logRealtime('Proactive message failed: ' + e.message);
        }

        proactive = resolveProactivePromptText(proactive);
        if (!proactive) return;

        logRealtime('Proactive prompt: ' + proactive);
        showSiriWave(false);
        await speakText(proactive, { resumeListening: isListeningMode, useOverlay: true });
    }, 5000);
}

async function runLiveTestsPanel() {
    markUserInteraction();
    logRealtime('Running live tests...');
    try {
        var res = await fetch(apiBase + '/api/live-tests');
        var payload = await res.json();
        if (!payload.ok) throw new Error(payload.error || 'Live test failure');

        var summary = 'Live tests: ' + payload.data.passed + '/' + payload.data.total_tests + ' passed.';
        logRealtime(summary);

        var lines = payload.data.results.map(function (r) {
            var mark = r.ok ? 'PASS' : 'FAIL';
            var preview = r.response_preview || r.error || '';
            return mark + ' [' + r.elapsed_ms + 'ms] ' + r.command + ' -> ' + preview;
        });
        logRealtime(lines.join('\n'));
    } catch (e) {
        logRealtime('Live tests failed: ' + e.message);
    }
}

async function exportResponsesPanel() {
    markUserInteraction();
    try {
        var exportData = null;
        if (window.eel && typeof eel.get_responses_export === 'function') {
            exportData = await eel.get_responses_export()();
        } else {
            var exportRes = await fetchApiWithTimeout('/api/export/responses', null, 8000);
            if (!exportRes.ok) {
                throw new Error('Export endpoint failed (' + exportRes.status + ')');
            }
            var exportPayload = await exportRes.json().catch(function () { return {}; });
            exportData = exportPayload.data || exportPayload;
        }
        var blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = 'aiba_responses_export.json';
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        logRealtime('Response export downloaded.');
    } catch (e) {
        logRealtime('Export failed: ' + e.message);
    }
}

async function toggleRoleplayPanel() {
    markUserInteraction();
    try {
        var statusRes = await fetch(apiBase + '/api/roleplay');
        var statusPayload = await statusRes.json();
        var enabled = !!(statusPayload && statusPayload.data && statusPayload.data.enabled);

        if (enabled) {
            await fetch(apiBase + '/api/roleplay', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled: false })
            });
            logRealtime('Roleplay disabled.');
        } else {
            await fetch(apiBase + '/api/roleplay', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    persona: 'a cute Pakistani girl assistant who is kind, natural, and respectful',
                    style: 'natural and warm'
                })
            });
            logRealtime('Roleplay enabled.');
        }
    } catch (e) {
        logRealtime('Roleplay toggle failed: ' + e.message);
    }
}
