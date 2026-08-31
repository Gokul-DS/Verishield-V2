/* ==========================================================================
   VeriShield - Vanilla JavaScript Interactivity
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
    initDropzone();
    initRiskMeterAnimation();
    initLogoutConfirmation();
});

/**
 * Drag & Drop and Instant Image Preview
 */
function initDropzone() {
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('document_file');
    const prompt = document.getElementById('dropzonePrompt');
    const previewContainer = document.getElementById('previewContainer');
    const imagePreview = document.getElementById('imagePreview');
    const fileNameDisplay = document.getElementById('fileNameDisplay');
    const fileSizeDisplay = document.getElementById('fileSizeDisplay');
    const screeningForm = document.getElementById('screeningForm');
    const submitBtn = document.getElementById('submitBtn');
    const btnText = document.getElementById('btnText');
    const btnSpinner = document.getElementById('btnSpinner');
    const loadingMessage = document.getElementById('loadingMessage');

    if (!dropzone || !fileInput) return;

    // Drag over styling
    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add('dragover');
        });
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
        });
    });

    // Handle dropped files
    dropzone.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            fileInput.files = files;
            handleFileSelect(files[0]);
        }
    });

    // Handle file input change
    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            handleFileSelect(fileInput.files[0]);
        }
    });

    function handleFileSelect(file) {
        // Size validation (5 MB)
        if (file.size > 5 * 1024 * 1024) {
            alert('File is too large! Maximum allowed size is 5 MB.');
            resetFileUpload();
            return;
        }

        // Extension validation
        const validExtensions = ['jpg', 'jpeg', 'png', 'pdf'];
        const ext = file.name.split('.').pop().toLowerCase();
        if (!validExtensions.includes(ext)) {
            alert('Invalid file format. Please upload JPG, PNG, or PDF.');
            resetFileUpload();
            return;
        }

        fileNameDisplay.textContent = file.name;
        fileSizeDisplay.textContent = (file.size / (1024 * 1024)).toFixed(2) + ' MB';

        // Image preview
        if (file.type.startsWith('image/')) {
            const reader = new FileReader();
            reader.onload = (e) => {
                imagePreview.src = e.target.result;
                prompt.classList.add('hidden');
                previewContainer.classList.remove('hidden');
            };
            reader.readAsDataURL(file);
        } else {
            // PDF icon placeholder
            imagePreview.src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" fill="%23dc2626" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><text x="7" y="16" fill="%23fff" font-size="6" font-family="sans-serif">PDF DOC</text></svg>';
            prompt.classList.add('hidden');
            previewContainer.classList.remove('hidden');
        }
    }

    // Form submit loading state
    if (screeningForm) {
        screeningForm.addEventListener('submit', (e) => {
            if (submitBtn) {
                submitBtn.disabled = true;
                if (btnText) btnText.textContent = 'Processing Screening...';
                if (btnSpinner) btnSpinner.classList.remove('hidden');
                if (loadingMessage) loadingMessage.classList.remove('hidden');
            }
        });
    }
}

/**
 * Resets uploaded file input
 */
function resetFileUpload() {
    const fileInput = document.getElementById('document_file');
    const prompt = document.getElementById('dropzonePrompt');
    const previewContainer = document.getElementById('previewContainer');
    const useDemoInput = document.getElementById('use_demo_sample');
    
    if (fileInput) fileInput.value = '';
    if (useDemoInput) useDemoInput.value = 'false';
    if (prompt) prompt.classList.remove('hidden');
    if (previewContainer) previewContainer.classList.add('hidden');
}

/**
 * Quick Auto-fill for Hackathon Alex Morgan Specimen
 */
function fillAlexMorganDemo() {
    const name = document.getElementById('full_name');
    const dob = document.getElementById('dob');
    const gender = document.getElementById('gender');
    const docType = document.getElementById('document_type');
    const docNum = document.getElementById('document_number');

    if (name) name.value = 'Alex Morgan';
    if (dob) dob.value = '1995-05-15';
    if (gender) gender.value = 'Male';
    if (docType) docType.value = 'Driving Licence';
    if (docNum) docNum.value = 'DL-9876543210';

    useSampleSpecimen();
}

/**
 * Attach Synthetic Sample Specimen
 */
function useSampleSpecimen() {
    const prompt = document.getElementById('dropzonePrompt');
    const previewContainer = document.getElementById('previewContainer');
    const imagePreview = document.getElementById('imagePreview');
    const fileNameDisplay = document.getElementById('fileNameDisplay');
    const fileSizeDisplay = document.getElementById('fileSizeDisplay');
    const useDemoInput = document.getElementById('use_demo_sample');

    if (useDemoInput) useDemoInput.value = 'true';
    if (imagePreview) imagePreview.src = '/static/demo/sample_id.png';
    if (fileNameDisplay) fileNameDisplay.textContent = 'synthetic_sample_specimen.png';
    if (fileSizeDisplay) fileSizeDisplay.textContent = 'Sample Demo Document';

    if (prompt) prompt.classList.add('hidden');
    if (previewContainer) previewContainer.classList.remove('hidden');
}

/**
 * Auto fill login demo credentials
 */
function autoFillDemoCreds() {
    const userField = document.getElementById('username');
    const passField = document.getElementById('password');
    if (userField) userField.value = 'admin';
    if (passField) passField.value = 'admin123';
}

/**
 * Risk Meter Animation on Results Page
 */
function initRiskMeterAnimation() {
    const meter = document.querySelector('.risk-circle-meter');
    if (!meter) return;

    const score = parseInt(meter.getAttribute('data-score') || '0', 10);
    let borderColor = '#16a34a'; // Green
    if (score >= 60) {
        borderColor = '#dc2626'; // Red
    } else if (score >= 30) {
        borderColor = '#d97706'; // Orange
    }

    meter.style.borderColor = borderColor;
}

/**
 * Logout Confirmation
 */
function initLogoutConfirmation() {
    const logoutBtns = document.querySelectorAll('.logout-btn');
    logoutBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            if (!confirm('Are you sure you want to log out of VeriShield?')) {
                e.preventDefault();
            }
        });
    });
}
