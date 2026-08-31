document.addEventListener('DOMContentLoaded', () => {
    // 1. Drag and Drop File Upload
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('document_file');
    const previewContainer = document.getElementById('preview-container');
    const previewImage = document.getElementById('preview-image');
    const uploadForm = document.getElementById('screening-form');
    const processingModal = document.getElementById('processing-modal');

    if (dropzone && fileInput) {
        dropzone.addEventListener('click', () => fileInput.click());

        ['dragenter', 'dragover'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                dropzone.classList.add('dragover');
            }, false);
        });

        ['dragleave', 'drop'].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                dropzone.classList.remove('dragover');
            }, false);
        });

        dropzone.addEventListener('drop', (e) => {
            if (e.dataTransfer.files.length > 0) {
                fileInput.files = e.dataTransfer.files;
                handleFileSelect(fileInput.files[0]);
            }
        });

        fileInput.addEventListener('change', () => {
            if (fileInput.files.length > 0) {
                handleFileSelect(fileInput.files[0]);
            }
        });
    }

    function handleFileSelect(file) {
        if (!file) return;
        const validTypes = ['image/jpeg', 'image/png', 'image/jpg', 'application/pdf'];
        if (!validTypes.includes(file.type) && !file.name.match(/\.(jpg|jpeg|png|pdf)$/i)) {
            alert('Please upload a valid document image (JPG, PNG) or PDF.');
            return;
        }

        if (file.type.startsWith('image/')) {
            const reader = new FileReader();
            reader.onload = (e) => {
                if (previewImage && previewContainer) {
                    previewImage.src = e.target.result;
                    previewContainer.style.display = 'block';
                }
            };
            reader.readAsDataURL(file);
        } else {
            if (previewContainer) {
                previewContainer.innerHTML = `<div class="p-3 bg-light rounded text-muted"><b>PDF Document Attached:</b> ${file.name} (${Math.round(file.size / 1024)} KB)</div>`;
                previewContainer.style.display = 'block';
            }
        }
    }

    // 2. Stage Progress Animation during Submission
    if (uploadForm && processingModal) {
        uploadForm.addEventListener('submit', () => {
            processingModal.style.display = 'flex';
            animateProcessingStages();
        });
    }

    function animateProcessingStages() {
        const stages = ['stage-upload', 'stage-ocr', 'stage-mrz', 'stage-val', 'stage-for', 'stage-face', 'stage-risk'];
        stages.forEach((stgId, idx) => {
            setTimeout(() => {
                const el = document.getElementById(stgId);
                if (el) {
                    el.classList.add('completed');
                    const badge = el.querySelector('.stage-badge');
                    if (badge) badge.innerHTML = '✓';
                }
            }, (idx + 1) * 350);
        });
    }

    // 3. Quick Scenario Fill
    window.selectDemoScenario = function(scenarioId, filename, name, docNum, type, dob, exp, nat) {
        document.getElementById('demo_scenario').value = filename;
        document.getElementById('full_name').value = name;
        document.getElementById('document_number').value = docNum;
        document.getElementById('document_type').value = type;
        if (document.getElementById('dob')) document.getElementById('dob').value = dob;
        if (document.getElementById('expiry_date')) document.getElementById('expiry_date').value = exp;
        if (document.getElementById('nationality')) document.getElementById('nationality').value = nat;

        // Auto trigger submit for fast judge demo
        const form = document.getElementById('screening-form');
        if (form) {
            form.submit();
        }
    };
});
