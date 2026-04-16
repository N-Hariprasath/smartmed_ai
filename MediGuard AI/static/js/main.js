/* ─────────────────────────────────────────────────────────────────────
   SmartMed AI – Main JavaScript
───────────────────────────────────────────────────────────────────── */

'use strict';

// ── Toast Notifications ──────────────────────────────────────────────
const Toast = {
  container: null,
  init() {
    this.container = document.getElementById('toast-container');
    if (!this.container) {
      this.container = document.createElement('div');
      this.container.id = 'toast-container';
      document.body.appendChild(this.container);
    }
  },
  show(message, type = 'info', duration = 4000) {
    if (!this.container) this.init();
    const icons = { success: '✅', error: '❌', info: '💊', warning: '⚠️' };
    const classMap = { success: 'success', error: 'error', warning: 'warning' };
    const toast = document.createElement('div');
    toast.className = `toast toast-${classMap[type] || 'info'}`;
    toast.innerHTML = `<span>${icons[type] || icons.info}</span><span>${message}</span>`;
    this.container.appendChild(toast);
    setTimeout(() => toast.remove(), duration);
  }
};

// ── Offline Detection ────────────────────────────────────────────────
function initOfflineDetection() {
  const banner = document.getElementById('offline-banner');
  if (!banner) return;
  function update() {
    if (!navigator.onLine) banner.classList.add('show');
    else banner.classList.remove('show');
  }
  window.addEventListener('online', update);
  window.addEventListener('offline', update);
  update();
}

// ── Dark Mode ────────────────────────────────────────────────────────
const ThemeManager = {
  init() {
    const saved = localStorage.getItem('smartmed_dark_mode');
    const isDark = saved !== null ? saved === 'true' : true;
    this.apply(isDark);
    const toggle = document.getElementById('dark-mode-toggle');
    if (toggle) {
      toggle.checked = isDark;
      toggle.addEventListener('change', () => {
        this.apply(toggle.checked);
        this.save(toggle.checked);
      });
    }
  },
  apply(isDark) {
    document.body.classList.toggle('light-mode', !isDark);
    localStorage.setItem('smartmed_dark_mode', isDark);
  },
  save(isDark) {
    fetch('/settings/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dark_mode: isDark })
    }).catch(() => {});
  }
};

// ── Mobile Sidebar ───────────────────────────────────────────────────
function initSidebar() {
  const btn = document.querySelector('.mobile-menu-btn');
  const sidebar = document.querySelector('.sidebar');
  if (!btn || !sidebar) return;
  btn.addEventListener('click', () => sidebar.classList.toggle('open'));
  document.addEventListener('click', (e) => {
    if (!sidebar.contains(e.target) && !btn.contains(e.target)) {
      sidebar.classList.remove('open');
    }
  });
}

// ── Reminder Popup System ────────────────────────────────────────────
const ReminderSystem = {
  popup: null,
  checkInterval: null,
  currentReminderId: null,

  init() {
    this.startChecking();
  },

  startChecking() {
    this.checkNow();
    // Check every minute
    this.checkInterval = setInterval(() => this.checkNow(), 60000);
  },

  async checkNow() {
    try {
      const res = await fetch('/api/reminders');
      if (!res.ok) return;
      const data = await res.json();
      const reminders = data.data || [];
      const now = new Date();
      const currentTime = now.getHours() * 60 + now.getMinutes();

      for (const r of reminders) {
        if (r.status !== 'pending') continue;
        const parts = (r.reminder_time || '00:00:00').split(':');
        const remTime = parseInt(parts[0]) * 60 + parseInt(parts[1]);
        const diff = currentTime - remTime;
        if (diff >= 0 && diff <= 2) {
          this.showPopup(r);
          break;
        }
      }
    } catch (e) { /* silent */ }
  },

  showPopup(reminder) {
    // Notify via Toast instead of popup modal
    Toast.show(`It's Medicine Time: ${reminder.medicine_name} (${reminder.dosage})`, 'warning', 10000);
    
    // Browser notification
    if ('Notification' in window && Notification.permission === 'granted') {
      new Notification('💊 SmartMed AI', {
        body: `Time to take ${reminder.medicine_name} (${reminder.dosage})`,
        icon: '/static/img/icon.png'
      });
    }

    // Add a pulsing dot to the Medicine Time nav link
    const medTimeLink = document.querySelector('a[href="/medicine_time"]');
    if (medTimeLink && !medTimeLink.querySelector('.nav-dot')) {
      const dot = document.createElement('span');
      dot.className = 'nav-dot';
      dot.style = 'background:var(--danger);width:8px;height:8px;border-radius:50%;margin-left:auto;box-shadow:0 0 8px var(--danger);animation:emergencyPulse 1s infinite;';
      medTimeLink.appendChild(dot);
    }
  },

  async respond(status) {
    if (!this.currentReminderId) return;
    const form = new FormData();
    form.append('status', status);
    try {
      await fetch(`/reminders/update/${this.currentReminderId}`, { method: 'POST', body: form });
      const msg = status === 'taken' ? '✅ Dose marked as taken!' : status === 'snoozed' ? '⏰ Snoozed for 10 minutes' : '';
      if (msg) Toast.show(msg, status === 'taken' ? 'success' : 'info');
      if (status === 'missed') {
        await this.notifyFamily();
      }
    } catch (e) { /* silent */ }
    this.currentReminderId = null;
  },

  snooze(minutes) {
    if (!this.currentReminderId) return;
    const form = new FormData();
    form.append('status', 'snoozed');
    form.append('snooze_mins', minutes);
    fetch(`/reminders/update/${this.currentReminderId}`, { method: 'POST', body: form })
      .then(() => Toast.show(`⏰ Snoozed for ${minutes} minutes`, 'info'))
      .catch(() => {});
    this.currentReminderId = null;
  },

  async notifyFamily() {
    try {
      await fetch('/family/alert', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: 'A dose was missed – please check on the patient.' })
      });
      Toast.show('Family contacts have been notified', 'warning', 5000);
    } catch (e) { /* silent */ }
  }
};

// ── Request Notification Permission ─────────────────────────────────
function requestNotificationPermission() {
  if ('Notification' in window && Notification.permission === 'default') {
    Notification.requestPermission();
  }
}

// ── Adherence Ring Animation ─────────────────────────────────────────
function animateAdherenceRing() {
  const ring = document.querySelector('.ring-fill');
  if (!ring) return;
  const pct = parseFloat(ring.dataset.pct || 0);
  const circumference = 2 * Math.PI * 50; // r=50
  const offset = circumference - (pct / 100) * circumference;
  setTimeout(() => { ring.style.strokeDashoffset = offset; }, 300);
}

// ── Progress Bars Animation ──────────────────────────────────────────
function animateProgressBars() {
  document.querySelectorAll('.progress-fill[data-width]').forEach(bar => {
    setTimeout(() => { bar.style.width = bar.dataset.width + '%'; }, 300);
  });
}

// ── Form AJAX Helpers ────────────────────────────────────────────────
async function submitForm(formEl, url, successMsg, onSuccess) {
  const btn = formEl.querySelector('[type="submit"]');
  const originalHTML = btn ? btn.innerHTML : '';
  if (btn) { btn.innerHTML = '<span class="loader"></span>'; btn.disabled = true; }
  try {
    const res = await fetch(url, { method: 'POST', body: new FormData(formEl) });
    const data = await res.json();
    if (data.success) {
      Toast.show(successMsg || data.message || 'Success!', 'success');
      if (onSuccess) onSuccess(data);
    } else {
      Toast.show(data.message || 'Something went wrong', 'error');
    }
  } catch (e) {
    Toast.show('Network error. Please try again.', 'error');
  } finally {
    if (btn) { btn.innerHTML = originalHTML; btn.disabled = false; }
  }
}

// ── Modal Helpers ────────────────────────────────────────────────────
const Modal = {
  open(id) {
    const overlay = document.getElementById(id);
    if (overlay) overlay.classList.add('active');
  },
  close(id) {
    const overlay = document.getElementById(id);
    if (overlay) overlay.classList.remove('active');
  },
  closeAll() {
    document.querySelectorAll('.modal-overlay.active').forEach(m => m.classList.remove('active'));
  }
};

// Click outside modal to close
document.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-overlay')) Modal.closeAll();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') Modal.closeAll();
});

// ── Voice Reminder UI ────────────────────────────────────────────────
const VoiceUI = {
  btn: null,
  speaking: false,

  init() {
    this.btn = document.getElementById('voice-btn');
    if (!this.btn) return;
    this.btn.addEventListener('click', () => this.toggle());
  },

  toggle() {
    if (this.speaking) {
      this.stop();
    } else {
      this.speak();
    }
  },

  speak(text) {
    if (!('speechSynthesis' in window)) {
      Toast.show('Speech not supported in this browser', 'error');
      return;
    }
    const statusEl = document.getElementById('voice-status');
    const medName = document.querySelector('#voice-med-select')?.value || 'your medicine';
    const msg = text || `Reminder: It is time to take ${medName}. Please take your dose now and stay healthy.`;
    const utter = new SpeechSynthesisUtterance(msg);
    utter.rate = 0.9;
    utter.pitch = 1;
    utter.volume = 1;
    utter.onstart = () => {
      this.speaking = true;
      this.btn.classList.add('listening');
      this.btn.textContent = '🔇';
      if (statusEl) statusEl.textContent = 'Speaking…';
    };
    utter.onend = () => {
      this.speaking = false;
      this.btn.classList.remove('listening');
      this.btn.textContent = '🎤';
      if (statusEl) statusEl.textContent = 'Click to speak reminder';
    };
    speechSynthesis.speak(utter);
  },

  stop() {
    speechSynthesis.cancel();
    this.speaking = false;
    if (this.btn) { this.btn.classList.remove('listening'); this.btn.textContent = '🎤'; }
  }
};

// ── Emergency Mode ───────────────────────────────────────────────────
const EmergencyMode = {
  init() {
    const btn = document.getElementById('emergency-btn');
    if (!btn) return;
    btn.addEventListener('click', () => this.trigger());
  },

  trigger() {
    const overlay = document.getElementById('emergency-modal');
    if (overlay) overlay.classList.add('active');

    // Auto-notify family
    fetch('/family/alert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: '🚨 EMERGENCY: Patient needs immediate assistance!' })
    }).then(() => {
      Toast.show('🚨 Emergency alert sent to all family contacts!', 'error', 6000);
    }).catch(() => {});
  }
};

// ── Drug Interaction Checker ─────────────────────────────────────────
const InteractionChecker = {
  init() {
    const form = document.getElementById('interaction-form');
    if (!form) return;
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const med1 = document.getElementById('med1-input')?.value?.trim();
      const med2 = document.getElementById('med2-input')?.value?.trim();
      if (!med1 || !med2) { Toast.show('Enter both medicine names', 'error'); return; }
      await this.check(med1, med2);
    });
  },

  async check(med1, med2) {
    const resultEl = document.getElementById('interaction-result');
    const btn = document.querySelector('#interaction-form [type="submit"]');
    if (btn) { btn.innerHTML = '<span class="loader"></span> Checking…'; btn.disabled = true; }
    try {
      const res = await fetch('/interactions/check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ medicine1: med1, medicine2: med2 })
      });
      const data = await res.json();
      if (resultEl) this.displayResult(resultEl, data);
    } catch (e) {
      Toast.show('Error checking interactions', 'error');
    } finally {
      if (btn) { btn.innerHTML = '🔍 Check Interaction'; btn.disabled = false; }
    }
  },

  displayResult(el, data) {
    const icons = { safe: '✅', moderate: '⚠️', severe: '🚨' };
    const labels = { safe: 'SAFE', moderate: 'MODERATE INTERACTION', severe: 'SEVERE INTERACTION' };
    el.className = `interaction-result ${data.severity}`;
    el.style.display = 'block';
    el.innerHTML = `
      <div class="severity-indicator">
        <div class="severity-dot"></div>
        <span>${icons[data.severity]} ${labels[data.severity]}</span>
      </div>
      <strong>${data.medicine1} + ${data.medicine2}</strong>
      <p style="margin-top:0.5rem;color:var(--text-secondary);font-size:0.9rem">${data.description}</p>
    `;
  }
};

// ── Smart Upload Preview ─────────────────────────────────────────────
function initUploadPreview() {
  const input = document.getElementById('prescription-file');
  const preview = document.getElementById('upload-preview');
  const zone = document.querySelector('.upload-zone');
  if (!input) return;

  zone?.addEventListener('click', () => input.click());
  zone?.addEventListener('dragover', (e) => { e.preventDefault(); zone.classList.add('dragover'); });
  zone?.addEventListener('dragleave', () => zone.classList.remove('dragover'));
  zone?.addEventListener('drop', (e) => {
    e.preventDefault();
    zone.classList.remove('dragover');
    if (e.dataTransfer.files[0]) {
      input.files = e.dataTransfer.files;
      input.dispatchEvent(new Event('change'));
    }
  });

  input.addEventListener('change', () => {
    const file = input.files[0];
    if (!file || !preview) return;
    if (file.type.startsWith('image/')) {
      const reader = new FileReader();
      reader.onload = (e) => {
        preview.innerHTML = `<img src="${e.target.result}" style="max-width:100%;max-height:200px;border-radius:8px;margin-top:1rem" alt="Preview">`;
      };
      reader.readAsDataURL(file);
    } else {
      preview.innerHTML = `<p style="margin-top:1rem;color:var(--text-muted)">📄 ${file.name}</p>`;
    }
  });
}

// ── Page-specific init ───────────────────────────────────────────────
function initPage() {
  const page = document.body.dataset.page;

  if (page === 'medicines') {
    initMedicinesPage();
  } else if (page === 'dashboard') {
    animateAdherenceRing();
    animateProgressBars();
    checkUserInteractions();
    initCountdownTimer();
  } else if (page === 'reports') {
    loadWeeklyReport();
  } else if (page === 'interactions') {
    InteractionChecker.init();
  } else if (page === 'prescriptions') {
    initUploadPreview();
    initPrescriptionUpload();
  } else if (page === 'family') {
    initFamilyPage();
  } else if (page === 'settings') {
    initSettingsPage();
  } else if (page === 'reminders') {
    initRemindersPage();
  }
}

// ─── Medicines Page ──────────────────────────────────────────────────
function initMedicinesPage() {
  const addForm = document.getElementById('add-medicine-form');
  if (addForm) {
    addForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      await submitForm(addForm, '/medicines/add', 'Medicine added!', () => {
        setTimeout(() => location.reload(), 800);
      });
    });
  }

  document.querySelectorAll('.delete-med-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      if (!confirm('Delete this medicine? This action cannot be undone.')) return;
      const id = btn.dataset.id;
      btn.disabled = true;
      const res = await fetch(`/medicines/delete/${id}`, { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        Toast.show('Medicine deleted', 'success');
        const card = document.getElementById(`med-card-${id}`);
        if (card) {
          card.style.transition = 'opacity 0.3s, transform 0.3s';
          card.style.opacity = '0';
          card.style.transform = 'scale(0.9)';
          setTimeout(() => card.remove(), 300);
        }
      } else {
        Toast.show(data.message, 'error');
        btn.disabled = false;
      }
    });
  });

  document.querySelectorAll('.edit-med-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const card = document.getElementById(`med-card-${btn.dataset.id}`);
      if (!card) return;
      document.getElementById('edit-med-id').value = btn.dataset.id;
      document.getElementById('edit-med-name').value = card.dataset.name || '';
      document.getElementById('edit-med-dosage').value = card.dataset.dosage || '';
      const timingEl = document.getElementById('edit-med-timing');
      if (timingEl) timingEl.value = card.dataset.timing || '';
      const freqEl = document.getElementById('edit-med-frequency');
      if (freqEl) freqEl.value = card.dataset.frequency || '';
      const typeEl = document.getElementById('edit-med-type');
      if (typeEl) typeEl.value = card.dataset.type || 'tablet';
      const startEl = document.getElementById('edit-med-start');
      if (startEl) startEl.value = card.dataset.start || '';
      const endEl = document.getElementById('edit-med-end');
      if (endEl) endEl.value = card.dataset.end || '';
      document.getElementById('edit-med-notes').value = card.dataset.notes || '';
      document.getElementById('edit-med-stock').value = card.dataset.stock || 0;
      const patientEl = document.getElementById('edit-med-patient');
      if (patientEl) patientEl.value = card.dataset.patient || '';
      // Sync color picker
      const color = card.dataset.color || 'blue';
      document.getElementById('edit-color-input').value = color;
      document.querySelectorAll('#edit-color-picker .color-dot').forEach(d => {
        d.classList.toggle('active', d.dataset.color === color);
      });
      Modal.open('edit-medicine-modal');
    });
  });

  const editForm = document.getElementById('edit-medicine-form');
  if (editForm) {
    editForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const id = document.getElementById('edit-med-id').value;
      await submitForm(editForm, `/medicines/edit/${id}`, 'Medicine updated!', () => {
        setTimeout(() => location.reload(), 800);
      });
    });
  }

  // Color pickers
  function initColorPicker(pickerId, inputId) {
    const picker = document.getElementById(pickerId);
    const input = document.getElementById(inputId);
    if (!picker || !input) return;
    picker.querySelectorAll('.color-dot').forEach(dot => {
      dot.addEventListener('click', () => {
        picker.querySelectorAll('.color-dot').forEach(d => d.classList.remove('active'));
        dot.classList.add('active');
        input.value = dot.dataset.color;
      });
    });
  }
  initColorPicker('add-color-picker', 'add-color-input');
  initColorPicker('edit-color-picker', 'edit-color-input');
}

async function checkUserInteractions() {
  try {
    const res = await fetch('/interactions/user-check', { method: 'POST' });
    const data = await res.json();
    if (data.alerts && data.alerts.length > 0) {
      const container = document.getElementById('interaction-alerts');
      if (!container) return;
      container.innerHTML = '';
      data.alerts.forEach(a => {
        const div = document.createElement('div');
        const clsMap = { severe: 'alert-danger', moderate: 'alert-warning', safe: 'alert-success' };
        div.className = `alert ${clsMap[a.severity] || 'alert-info'}`;
        div.innerHTML = `<span>${a.severity === 'severe' ? '🚨' : '⚠️'}</span>
          <div><strong>${a.medicine1} + ${a.medicine2}</strong><br>
          <span style="font-size:0.85rem">${a.description}</span></div>`;
        container.appendChild(div);
      });
    }
  } catch (e) { /* silent */ }
}

// ─── Reminders Page ──────────────────────────────────────────────────
function initRemindersPage() {
  document.querySelectorAll('.reminder-action-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      const id = btn.dataset.id;
      const status = btn.dataset.status;
      const form = new FormData();
      form.append('status', status);
      const res = await fetch(`/reminders/update/${id}`, { method: 'POST', body: form });
      const data = await res.json();
      if (data.success) {
        Toast.show(status === 'taken' ? '✅ Marked as taken!' : status === 'snoozed' ? '⏰ Snoozed!' : 'Updated!', 'success');
        setTimeout(() => location.reload(), 700);
      }
    });
  });
}

// ─── Reports Page ────────────────────────────────────────────────────
async function loadWeeklyReport() {
  try {
    const res = await fetch('/reports/weekly');
    const data = await res.json();
    if (data.error) return;
    renderWeeklyChart(data);
    renderAdherenceSummary(data);
  } catch (e) { console.error(e); }
}

function renderWeeklyChart(data) {
  const canvas = document.getElementById('weekly-chart');
  if (!canvas || !window.Chart) return;
  const ctx = canvas.getContext('2d');
  const labels = data.labels.map(d => {
    const dt = new Date(d);
    return dt.toLocaleDateString('en', { weekday: 'short', month: 'short', day: 'numeric' });
  });
  new Chart(ctx, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          label: 'Taken',
          data: data.taken,
          backgroundColor: 'rgba(16,185,129,0.7)',
          borderColor: '#10b981',
          borderWidth: 2,
          borderRadius: 6
        },
        {
          label: 'Missed',
          data: data.missed,
          backgroundColor: 'rgba(239,68,68,0.7)',
          borderColor: '#ef4444',
          borderWidth: 2,
          borderRadius: 6
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: '#94a3b8', font: { family: 'Inter' } } }
      },
      scales: {
        x: { ticks: { color: '#64748b' }, grid: { color: 'rgba(255,255,255,0.05)' } },
        y: { ticks: { color: '#64748b', stepSize: 1 }, grid: { color: 'rgba(255,255,255,0.05)' }, beginAtZero: true }
      }
    }
  });
}

function renderAdherenceSummary(data) {
  const totalTaken = data.taken.reduce((a, b) => a + b, 0);
  const totalMissed = data.missed.reduce((a, b) => a + b, 0);
  const total = totalTaken + totalMissed;
  const pct = total > 0 ? Math.round((totalTaken / total) * 100) : 0;
  const el = document.getElementById('adherence-summary');
  if (el) {
    el.innerHTML = `
      <div style="font-size:2.5rem;font-weight:800;font-family:'Space Grotesk',sans-serif;color:var(--accent-light)">${pct}%</div>
      <div style="color:var(--text-muted);font-size:0.9rem">Weekly Adherence</div>
      <div style="margin-top:1rem;font-size:0.85rem">
        <span style="color:var(--success)">✅ ${totalTaken} taken</span> &nbsp;
        <span style="color:var(--danger)">❌ ${totalMissed} missed</span>
      </div>
    `;
  }
}

// ─── Prescription Upload Page ────────────────────────────────────────
function initPrescriptionUpload() {
  const form = document.getElementById('prescription-form');
  if (!form) return;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const fileInput = document.getElementById('prescription-file');
    if (!fileInput.files[0]) { Toast.show('Please select a file', 'error'); return; }
    await submitForm(form, '/prescriptions/upload', 'Prescription uploaded!', () => {
      setTimeout(() => location.reload(), 800);
    });
  });
}

// ─── Family Page ─────────────────────────────────────────────────────
function initFamilyPage() {
  const form = document.getElementById('add-contact-form');
  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const data = {
        name: document.getElementById('contact-name').value,
        phone: document.getElementById('contact-phone').value,
        email: document.getElementById('contact-email').value,
        relationship: document.getElementById('contact-relationship').value
      };
      try {
        const res = await fetch('/family/add', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data)
        });
        const result = await res.json();
        if (result.success) {
          Toast.show('Contact added!', 'success');
          setTimeout(() => location.reload(), 700);
        } else {
          Toast.show(result.message, 'error');
        }
      } catch (e) {
        Toast.show('Error adding contact', 'error');
      }
    });
  }

  document.querySelectorAll('.delete-contact-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      if (!confirm('Remove this contact?')) return;
      const res = await fetch(`/family/delete/${btn.dataset.id}`, { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        Toast.show('Contact removed', 'success');
        document.getElementById(`contact-${btn.dataset.id}`)?.remove();
      }
    });
  });

  const alertBtn = document.getElementById('send-alert-btn');
  if (alertBtn) {
    alertBtn.addEventListener('click', async () => {
      const res = await fetch('/family/alert', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: 'Manual alert: Please check on the patient.' })
      });
      const data = await res.json();
      Toast.show(`Alert simulated to ${data.contacts_notified} contact(s)`, 'success', 5000);
    });
  }
}

// ─── Settings Page ───────────────────────────────────────────────────
function initSettingsPage() {
  const dmToggle = document.getElementById('dark-mode-toggle');
  const notifToggle = document.getElementById('notifications-toggle');
  const langSelect = document.getElementById('language-select');

  function saveSettings() {
    const payload = {
      dark_mode: dmToggle?.checked ?? true,
      notifications: notifToggle?.checked ?? true,
      language: langSelect?.value ?? 'en'
    };
    fetch('/settings/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }).then(r => r.json()).then(d => {
      if (d.success) Toast.show('Settings saved!', 'success');
    }).catch(() => {});
  }

  [dmToggle, notifToggle].forEach(el => el?.addEventListener('change', saveSettings));
  langSelect?.addEventListener('change', saveSettings);
}

// ─── Login / Register ────────────────────────────────────────────────
function initAuthPage() {
  const loginForm = document.getElementById('login-form');
  const registerForm = document.getElementById('register-form');

  async function handleAuth(form, url) {
    if (!form) return;
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = form.querySelector('[type="submit"]');
      const orig = btn?.innerHTML;
      if (btn) { btn.innerHTML = '<span class="loader"></span>'; btn.disabled = true; }
      try {
        const res = await fetch(url, { method: 'POST', body: new FormData(form) });
        const data = await res.json();
        if (data.success) {
          Toast.show('Welcome to SmartMed AI! 🎉', 'success');
          setTimeout(() => { window.location.href = data.redirect; }, 700);
        } else {
          Toast.show(data.message || 'Error', 'error');
          if (btn) { btn.innerHTML = orig; btn.disabled = false; }
        }
      } catch (err) {
        Toast.show('Network error', 'error');
        if (btn) { btn.innerHTML = orig; btn.disabled = false; }
      }
    });
  }

  handleAuth(loginForm, '/login');
  handleAuth(registerForm, '/register');

  // Tab switching on auth page
  document.querySelectorAll('.auth-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.auth-tab').forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.auth-panel').forEach(p => p.classList.add('hidden'));
      tab.classList.add('active');
      const target = document.getElementById(tab.dataset.panel);
      if (target) target.classList.remove('hidden');
    });
  });
}

// ─── Countdown Timer ─────────────────────────────────────────────────
function initCountdownTimer() {
  const el = document.getElementById('countdown-timer');
  if (!el) return;
  const timeStr = el.dataset.time; // e.g. "09:00:00"
  if (!timeStr) return;

  function update() {
    const now = new Date();
    const parts = timeStr.split(':').map(Number);
    const target = new Date();
    target.setHours(parts[0], parts[1], parts[2] || 0, 0);
    let diff = Math.floor((target - now) / 1000);
    if (diff < 0) {
      el.textContent = 'Now!';
      el.style.color = 'var(--success)';
      return;
    }
    const h = Math.floor(diff / 3600);
    const m = Math.floor((diff % 3600) / 60);
    const s = diff % 60;
    el.textContent = h > 0
      ? `${h}h ${m}m ${s}s`
      : m > 0 ? `${m}m ${s}s` : `${s}s`;
    if (diff < 300) el.style.color = 'var(--warning)';
    if (diff < 60) el.style.color = 'var(--danger)';
  }
  update();
  setInterval(update, 1000);
}

// ─── Floating Particles ───────────────────────────────────────────────
function initParticles() {
  const count = 10; // Reduced for performance
  for (let i = 0; i < count; i++) {
    const p = document.createElement('div');
    p.className = 'particle';
    const size = Math.random() * 5 + 2;
    const colors = ['#00e5ff','#00b4d8','#7c4dff','#48cae4','#00e676'];
    p.style.cssText = `
      width:${size}px;height:${size}px;
      left:${Math.random()*100}vw;
      background:${colors[Math.floor(Math.random()*colors.length)]};
      animation-duration:${Math.random()*12+8}s;
      animation-delay:${Math.random()*8}s;
      opacity:${Math.random()*0.3+0.05};
    `;
    document.body.appendChild(p);
  }
}

// ─── Animated Stat Counters ───────────────────────────────────────────
function initCounters() {
  const els = document.querySelectorAll('.stat-value[data-target]');
  if (!els.length) return;
  const obs = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      const target = parseInt(el.dataset.target, 10);
      const suffix = el.dataset.suffix || '';
      const duration = 1200;
      const start = performance.now();
      const tick = (now) => {
        const elapsed = Math.min((now - start) / duration, 1);
        const ease = 1 - Math.pow(1 - elapsed, 3);
        el.textContent = Math.round(target * ease) + suffix;
        if (elapsed < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      obs.unobserve(el);
    });
  }, { threshold: 0.3 });
  els.forEach(el => obs.observe(el));
}

// ─── Stagger Card Reveal ──────────────────────────────────────────────
function initCardReveal() {
  const cards = document.querySelectorAll('.glass-card');
  const obs = new IntersectionObserver((entries) => {
    entries.forEach((entry, i) => {
      if (entry.isIntersecting) {
        setTimeout(() => {
          entry.target.style.opacity = '1';
          entry.target.style.transform = 'translateY(0)';
        }, i * 60);
        obs.unobserve(entry.target);
      }
    });
  }, { threshold: 0.08 });
  cards.forEach(c => {
    c.style.opacity = '0';
    c.style.transform = 'translateY(22px)';
    c.style.transition = 'opacity .5s ease, transform .5s cubic-bezier(.34,1.56,.64,1)';
    obs.observe(c);
  });
}

// ─── Typing Effect for page title ────────────────────────────────────
function initTypingEffect() {
  const el = document.querySelector('.page-title span, .typing-target');
  if (!el) return;
  const text = el.textContent;
  el.textContent = '';
  el.classList.add('typing-cursor');
  let i = 0;
  const type = () => {
    if (i < text.length) {
      el.textContent += text[i++];
      setTimeout(type, 45);
    } else {
      el.classList.remove('typing-cursor');
    }
  };
  setTimeout(type, 300);
}

// ─── Progress bar animate on scroll ──────────────────────────────────
function initProgressBars() {
  const bars = document.querySelectorAll('.progress-fill[data-width]');
  const obs = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.style.width = entry.target.dataset.width + '%';
        obs.unobserve(entry.target);
      }
    });
  }, { threshold: 0.3 });
  bars.forEach(b => { b.style.width = '0'; obs.observe(b); });
}

// ─── Ripple click effect on buttons ──────────────────────────────────
function initRipple() {
  document.querySelectorAll('.btn').forEach(btn => {
    btn.addEventListener('click', function(e) {
      const circle = document.createElement('span');
      const rect = this.getBoundingClientRect();
      const size = Math.max(rect.width, rect.height);
      circle.style.cssText = `
        position:absolute;width:${size}px;height:${size}px;
        border-radius:50%;transform:scale(0);
        background:rgba(255,255,255,.25);pointer-events:none;
        left:${e.clientX-rect.left-size/2}px;
        top:${e.clientY-rect.top-size/2}px;
        animation:rippleAnim .5s ease-out forwards;
      `;
      this.style.position = 'relative';
      this.style.overflow = 'hidden';
      this.appendChild(circle);
      setTimeout(() => circle.remove(), 500);
    });
  });
  // inject ripple keyframes once
  if (!document.getElementById('ripple-style')) {
    const s = document.createElement('style');
    s.id = 'ripple-style';
    s.textContent = '@keyframes rippleAnim{to{transform:scale(2.5);opacity:0}}';
    document.head.appendChild(s);
  }
}

// ─── Adherence Ring Animation ─────────────────────────────────────────
function animateRing() {
  const fill = document.querySelector('.ring-fill');
  if (!fill) return;
  const pct = parseInt(fill.dataset.pct || '0', 10);
  const circumference = 314;
  const offset = circumference - (pct / 100) * circumference;
  setTimeout(() => { fill.style.strokeDashoffset = offset; }, 200);
}

// ─── Glow on nav active link ──────────────────────────────────────────
function highlightNav() {
  const path = window.location.pathname;
  document.querySelectorAll('.nav-link').forEach(link => {
    const href = link.getAttribute('href') || '';
    if (path === href || (href !== '/' && path.startsWith(href))) {
      link.classList.add('active');
    }
  });
}

// ─── Global Init ─────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  Toast.init();
  initOfflineDetection();
  ThemeManager.init();
  initSidebar();
  initAuthPage();
  ReminderSystem.init();
  EmergencyMode.init();
  VoiceUI.init();
  requestNotificationPermission();
  initPage();

  // New animation features
  initParticles();
  initCounters();
  initCardReveal();
  initTypingEffect();
  initProgressBars();
  initRipple();
  animateRing();
  highlightNav();
});

