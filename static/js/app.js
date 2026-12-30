/* Global UI helpers: CSRF header, mobile sidebar drawer, dropzone, dynamic skill input */

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute('content') : '';
}

document.addEventListener('DOMContentLoaded', () => {
  // Mobile sidebar toggle
  const sidebar = document.getElementById('appSidebar');
  const backdrop = document.getElementById('sidebarBackdrop');
  const toggleBtn = document.getElementById('sidebarToggleBtn');
  const closeBtn = document.getElementById('sidebarCloseBtn');

  if (toggleBtn && sidebar && backdrop) {
    const closeSidebar = () => {
      sidebar.classList.remove('show');
      backdrop.classList.remove('show');
      document.body.style.overflow = '';
    };
    toggleBtn.addEventListener('click', () => {
      const opening = !sidebar.classList.contains('show');
      sidebar.classList.toggle('show');
      backdrop.classList.toggle('show');
      document.body.style.overflow = opening ? 'hidden' : '';
    });
    backdrop.addEventListener('click', closeSidebar);
    if (closeBtn) closeBtn.addEventListener('click', closeSidebar);
    sidebar.querySelectorAll('.nav-link').forEach((link) => {
      link.addEventListener('click', closeSidebar);
    });
  }

  // Resume Upload Dropzone
  const dropzone = document.getElementById('resumeDropzone');
  const fileInput = document.getElementById('resumeFileInput');
  const fileLabel = document.getElementById('selectedFileName');

  if (dropzone && fileInput) {
    dropzone.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) {
        const f = fileInput.files[0];
        const sizeKB = Math.round(f.size / 1024);
        if (fileLabel) {
          fileLabel.textContent = `Selected: ${f.name} (${sizeKB} KB)`;
          fileLabel.classList.remove('d-none');
        }
      }
    });
    ['dragenter', 'dragover'].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
      });
    });
    ['dragleave', 'drop'].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
      });
    });
    dropzone.addEventListener('drop', (e) => {
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        fileInput.files = e.dataTransfer.files;
        fileInput.dispatchEvent(new Event('change'));
      }
    });
  }

  // Assessment answered counter
  const assessmentForm = document.getElementById('assessmentForm');
  const answeredCountEl = document.getElementById('answeredCount');
  if (assessmentForm && answeredCountEl) {
    const updateCounter = () => {
      const names = new Set();
      assessmentForm.querySelectorAll('input[type="radio"]:checked').forEach((r) => names.add(r.name));
      answeredCountEl.textContent = names.size;
    };
    assessmentForm.addEventListener('change', updateCounter);
    updateCounter();
  }
});
