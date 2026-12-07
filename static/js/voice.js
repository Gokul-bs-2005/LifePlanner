const LANG_TO_BCP47 = {
  en: 'en-IN', kn: 'kn-IN', hi: 'hi-IN', ta: 'ta-IN', te: 'te-IN',
  ml: 'ml-IN', mr: 'mr-IN', bn: 'bn-IN', gu: 'gu-IN', pa: 'pa-IN',
  ur: 'ur-PK', es: 'es-ES', fr: 'fr-FR', de: 'de-DE'
};

let recognition = null;
let isRecording = false;
const ASSISTANT_VOICE_KEY = 'lifepilot-assistant-voice';

let voiceFeedbackTimer = null;

function playVoiceCue(kind = 'listening') {
  const AudioContext = window.AudioContext || window.webkitAudioContext;
  if (!AudioContext) return;
  try {
    const context = new AudioContext();
    const now = context.currentTime;

    const notes = kind === 'no-speech'
      ? [{ frequency: 420, start: 0, duration: 0.16 }, { frequency: 300, start: 0.14, duration: 0.22 }]
      : kind === 'capture'
        ? [{ frequency: 660, start: 0, duration: 0.12 }, { frequency: 880, start: 0.1, duration: 0.16 }]
        : [{ frequency: 520, start: 0, duration: 0.12 }, { frequency: 760, start: 0.1, duration: 0.18 }];

    notes.forEach(note => {
      const oscillator = context.createOscillator();
      const volume = context.createGain();
      oscillator.type = kind === 'no-speech' ? 'triangle' : 'sine';
      oscillator.frequency.setValueAtTime(note.frequency, now + note.start);
      volume.gain.setValueAtTime(0.0001, now + note.start);
      volume.gain.exponentialRampToValueAtTime(kind === 'no-speech' ? 0.04 : 0.055, now + note.start + 0.02);
      volume.gain.exponentialRampToValueAtTime(0.0001, now + note.start + note.duration);
      oscillator.connect(volume);
      volume.connect(context.destination);
      oscillator.start(now + note.start);
      oscillator.stop(now + note.start + note.duration + 0.02);
    });

    window.setTimeout(() => context.close(), 500);
  } catch (error) {
    console.warn('Voice feedback sound is unavailable in this browser.', error);
  }
}

function showVoiceFeedback(type, title, message) {
  let panel = document.getElementById('voiceFeedback');
  if (!panel) {
    panel = document.createElement('div');
    panel.id = 'voiceFeedback';
    panel.className = 'voice-feedback';
    panel.setAttribute('role', 'status');
    panel.setAttribute('aria-live', 'polite');
    document.body.appendChild(panel);
  }

  panel.className = `voice-feedback is-visible is-${type}`;
  panel.innerHTML = `
    <div class="voice-feedback-orb" aria-hidden="true">
      <span class="voice-feedback-ring ring-one"></span>
      <span class="voice-feedback-ring ring-two"></span>
      <i class="fa-solid ${type === 'capture' ? 'fa-check' : type === 'silent' ? 'fa-volume-xmark' : 'fa-microphone'}"></i>
    </div>
    <div class="voice-feedback-copy">
      <strong>${title}</strong>
      <span>${message}</span>
    </div>
  `;

  const micBtn = document.getElementById('micBtn');
  if (micBtn) {
    const rect = micBtn.getBoundingClientRect();
    panel.style.left = `${Math.max(12, Math.min(rect.left - 40, window.innerWidth - 320))}px`;
    panel.style.top = `${Math.max(12, rect.top - 118)}px`;
  }

  window.clearTimeout(voiceFeedbackTimer);
  if (type !== 'listening') {
    voiceFeedbackTimer = window.setTimeout(hideVoiceFeedback, 2600);
  }
}

function hideVoiceFeedback() {
  document.getElementById('voiceFeedback')?.classList.remove('is-visible');
}

function savedAssistantVoice() {
  try {
    return localStorage.getItem(ASSISTANT_VOICE_KEY) || '';
  } catch (error) {
    console.warn('Could not read the saved assistant voice.', error);
    return '';
  }
}

function saveAssistantVoice() {
  const select = document.getElementById('assistantVoice');
  if (!select) return;
  try {
    if (select.value) localStorage.setItem(ASSISTANT_VOICE_KEY, select.value);
    else localStorage.removeItem(ASSISTANT_VOICE_KEY);
  } catch (error) {
    console.warn('Could not save the assistant voice preference.', error);
  }
}

function populateAssistantVoices() {
  const select = document.getElementById('assistantVoice');
  const availability = document.getElementById('voiceAvailability');
  const previewButton = document.getElementById('voicePreviewBtn');
  if (!select || !availability) return;
  if (!('speechSynthesis' in window)) {
    select.disabled = true;
    if (previewButton) previewButton.disabled = true;
    if (availability) availability.textContent = 'Speech voices are not supported in this browser.';
    return;
  }

  const voices = window.speechSynthesis.getVoices();
  const saved = savedAssistantVoice();
  select.replaceChildren();
  if (!voices.length) {
    select.add(new Option('No voices available', ''));
    select.disabled = true;
    if (previewButton) previewButton.disabled = true;
    availability.textContent = 'No system voices are available in this browser.';
    return;
  }

  select.disabled = false;
  if (previewButton) previewButton.disabled = false;
  voices.forEach(voice => {
    const value = `${voice.name}|${voice.lang}`;
    select.add(new Option(`${voice.name} (${voice.lang})${voice.default ? ' — default' : ''}`, value));
  });
  const matchingVoice = voices.find(voice => `${voice.name}|${voice.lang}` === saved)
    || voices.find(voice => voice.lang.toLowerCase().startsWith((window.LIFEPILOT_LANG || 'en').toLowerCase()));
  select.value = matchingVoice ? `${matchingVoice.name}|${matchingVoice.lang}` : `${voices[0].name}|${voices[0].lang}`;
  saveAssistantVoice();
  availability.textContent = `${voices.length} voice${voices.length === 1 ? '' : 's'} available on this device.`;
}

function toggleVoiceInput() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const statusEl = document.getElementById('voiceStatus');
  const micBtn = document.getElementById('micBtn');
  const micWave = document.getElementById('micWave');

  if (!SpeechRecognition) {
    statusEl.textContent = 'Voice input is not supported in this browser; please type your message.';
    showVoiceFeedback('silent', 'Voice unavailable', 'This browser does not support speech input.');
    playVoiceCue('no-speech');
    return;
  }

  if (isRecording && recognition) {
    playVoiceCue('no-speech');
    showVoiceFeedback('silent', 'Listening stopped', 'You can review or send the text.');
    recognition.manualStop = true;
    recognition.stop();
    return;
  }

  recognition = new SpeechRecognition();
  const lang = window.LIFEPILOT_LANG || 'en';
  recognition.lang = LANG_TO_BCP47[lang] || 'en-IN';
  recognition.interimResults = true;
  recognition.continuous = false;

  let capturedSpeech = false;
  let noSpeechHandled = false;
  recognition.onstart = () => {
    isRecording = true;
    micBtn.classList.add('is-listening');
    micBtn.setAttribute('aria-pressed', 'true');
    micBtn.setAttribute('aria-label', 'Stop voice input');
    micBtn.title = 'Stop voice input';
    micWave?.classList.remove('d-none');
    statusEl.textContent = `Listening (${recognition.lang})...`;
    playVoiceCue('listening');
    showVoiceFeedback('listening', 'Listening...', 'Speak naturally now');
  };

  recognition.onresult = (event) => {
    let transcript = '';
    for (let i = 0; i < event.results.length; i++) {
      transcript += event.results[i][0].transcript;
      capturedSpeech = capturedSpeech || event.results[i].isFinal;
    }
    const chatInput = document.getElementById('chatInput');
    chatInput.value = transcript;
    if (transcript.trim()) {
      capturedSpeech = true;
      statusEl.textContent = 'Listening… keep speaking';
      showVoiceFeedback('listening', 'I can hear you', 'Keep speaking...');
    }
  };

  recognition.onerror = (event) => {
    if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
      statusEl.textContent = 'Microphone permission denied. Please allow mic access in your browser.';
    } else if (event.error === 'no-speech') {
      noSpeechHandled = true;
      statusEl.textContent = 'No speech detected. Tap the mic to try again.';
      playVoiceCue('no-speech');
      showVoiceFeedback('silent', 'No speech detected', 'Tap the mic and try again.');
    } else {
      statusEl.textContent = `Voice error: ${event.error}`;
    }
  };

  recognition.onend = () => {
    isRecording = false;
    micBtn.classList.remove('is-listening');
    micBtn.setAttribute('aria-pressed', 'false');
    micBtn.setAttribute('aria-label', 'Start voice input');
    micBtn.title = 'Start voice input';
    micWave?.classList.add('d-none');
    if (capturedSpeech) {
      statusEl.textContent = 'Voice captured — review it, then press Send.';
      playVoiceCue('capture');
      showVoiceFeedback('capture', 'Voice captured', 'Review the text, then press Send.');
    } else if (!noSpeechHandled && !recognition.manualStop) {
      statusEl.textContent = 'No speech detected. Tap the mic to try again.';
      playVoiceCue('no-speech');
      showVoiceFeedback('silent', 'No speech detected', 'Tap the mic and try again.');
    }
  };

  try {
    recognition.start();
  } catch (error) {
    statusEl.textContent = `Could not start voice input: ${error.message}`;
    console.error('Voice input error:', error);
  }
}

function speakWithAssistantVoice(text, lang) {
  if (!('speechSynthesis' in window)) return;
  const utter = new SpeechSynthesisUtterance(text);
  const selectedVoice = savedAssistantVoice();
  const voice = window.speechSynthesis.getVoices()
    .find(candidate => `${candidate.name}|${candidate.lang}` === selectedVoice);
  if (voice) {
    utter.voice = voice;
    utter.lang = voice.lang;
  } else {
    utter.lang = lang || 'en-IN';
  }
  const stopBtn = document.getElementById('stopSpeechBtn');
  utter.onstart = () => stopBtn?.classList.remove('d-none');
  utter.onend = () => stopBtn?.classList.add('d-none');
  utter.onerror = event => {
    stopBtn?.classList.add('d-none');
    console.error('Speech playback error:', event.error);
  };
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utter);
}

async function speakText(rawText, langCode) {
  if (!('speechSynthesis' in window)) return;
  try {
    const clean = await apiFetch('/api/voice/tts-clean', {
      method: 'POST',
      body: JSON.stringify({ text: rawText, language: langCode || window.LIFEPILOT_LANG || 'en' })
    });
    speakWithAssistantVoice(clean.speech_text, clean.bcp47 || 'en-IN');
  } catch (error) {
    console.error('TTS error:', error);
  }
}

function previewAssistantVoice() {
  speakWithAssistantVoice('Hello! This is how I will sound when reading your responses.', window.LIFEPILOT_LANG || 'en-IN');
}

function stopSpeaking() {
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel();
    document.getElementById('stopSpeechBtn')?.classList.add('d-none');
  }
}

document.addEventListener('DOMContentLoaded', populateAssistantVoices);
if ('speechSynthesis' in window) {
  window.speechSynthesis.onvoiceschanged = populateAssistantVoices;
}
