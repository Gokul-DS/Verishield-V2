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
                    previewImage.style.display = "";
                    previewImage.src = e.target.result;
                    previewContainer.style.display = 'block';
                }
            };
            reader.readAsDataURL(file);
        } else {
            if (previewContainer) {
                previewImage.style.display = "none";
                dropzone.querySelector(".dropzone-sub").textContent = file.name;
                previewContainer.style.display = 'block';
            }
        }
    }

    if (uploadForm && processingModal) {
        uploadForm.addEventListener('submit', () => {
            processingModal.style.display = 'flex';
        });
        window.addEventListener('pageshow', () => {
            processingModal.style.display = 'none';
        });
    }
});
