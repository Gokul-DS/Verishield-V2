class DocumentViewer {
    constructor(containerId, imageSrc, faceCoords = null, overlayBoxes = []) {
        this.container = document.getElementById(containerId);
        if (!this.container) return;

        this.imageSrc = imageSrc;
        this.faceCoords = faceCoords; // [x, y, w, h]
        this.overlayBoxes = overlayBoxes;

        this.zoomLevel = 1.0;
        this.rotation = 0;
        this.panX = 0;
        this.panY = 0;
        this.isDragging = false;
        this.startX = 0;
        this.startY = 0;
        this.overlaysVisible = false;

        this.init();
    }

    init() {
        this.viewport = this.container.querySelector('.viewer-viewport');
        this.canvasContainer = this.container.querySelector('.viewer-canvas-container');
        this.imgElement = this.container.querySelector('.viewer-doc-image');
        const card = this.container.parentElement;
        this.zoomDisplay = card.querySelector('.zoom-display');

        // Buttons
        this.btnZoomIn = card.querySelector('.btn-zoom-in');
        this.btnZoomOut = card.querySelector('.btn-zoom-out');
        this.btnRotate = card.querySelector('.btn-rotate');
        this.btnReset = card.querySelector('.btn-reset');
        this.btnFullscreen = card.querySelector('.btn-fullscreen');
        this.btnToggleOverlay = card.querySelector('.btn-toggle-overlay');

        if (this.btnZoomIn) this.btnZoomIn.addEventListener('click', () => this.zoom(0.2));
        if (this.btnZoomOut) this.btnZoomOut.addEventListener('click', () => this.zoom(-0.2));
        if (this.btnRotate) this.btnRotate.addEventListener('click', () => this.rotate());
        if (this.btnReset) this.btnReset.addEventListener('click', () => this.reset());
        if (this.btnFullscreen) this.btnFullscreen.addEventListener('click', () => this.toggleFullscreen());
        if (this.btnToggleOverlay) this.btnToggleOverlay.addEventListener('click', () => this.toggleOverlays());

        // Mouse Pan & Drag
        this.viewport.addEventListener('mousedown', (e) => {
            this.isDragging = true;
            this.startX = e.clientX - this.panX;
            this.startY = e.clientY - this.panY;
        });

        window.addEventListener('mousemove', (e) => {
            if (!this.isDragging) return;
            this.panX = e.clientX - this.startX;
            this.panY = e.clientY - this.startY;
            this.updateTransform();
        });

        window.addEventListener('mouseup', () => {
            this.isDragging = false;
        });

        // Wheel Zoom
        this.viewport.addEventListener('wheel', (e) => {
            e.preventDefault();
            const delta = e.deltaY < 0 ? 0.15 : -0.15;
            this.zoom(delta);
        });

        this.renderOverlays();
        this.updateTransform();
    }

    zoom(delta) {
        this.zoomLevel = Math.max(0.5, Math.min(3.5, this.zoomLevel + delta));
        if (this.zoomDisplay) {
            this.zoomDisplay.innerText = `${Math.round(this.zoomLevel * 100)}%`;
        }
        this.updateTransform();
    }

    rotate() {
        this.rotation = (this.rotation + 90) % 360;
        this.updateTransform();
    }

    reset() {
        this.zoomLevel = 1.0;
        this.rotation = 0;
        this.panX = 0;
        this.panY = 0;
        if (this.zoomDisplay) this.zoomDisplay.innerText = '100%';
        this.updateTransform();
    }

    toggleFullscreen() {
        if (!document.fullscreenElement) {
            this.container.parentElement.requestFullscreen().catch(() => {});
        } else {
            document.exitFullscreen().catch(() => {});
        }
    }

    toggleOverlays() {
        this.overlaysVisible = !this.overlaysVisible;
        const boxes = this.container.querySelectorAll('.overlay-box');
        boxes.forEach(b => {
            b.style.display = this.overlaysVisible ? 'block' : 'none';
        });
        if (this.btnToggleOverlay) {
            this.btnToggleOverlay.classList.toggle('active', this.overlaysVisible);
        }
    }

    renderOverlays() {
        if (!this.canvasContainer || !this.imgElement) return;

        const draw = () => {
            const { naturalWidth: width, naturalHeight: height } = this.imgElement;
            if (!width || !height) return;
            const addBox = ([x, y, w, h], kind) => {
                const box = document.createElement('div');
                box.className = 'overlay-box ' + kind;
                Object.assign(box.style, {
                    left: x / width * 100 + '%', top: y / height * 100 + '%',
                    width: w / width * 100 + '%', height: h / height * 100 + '%',
                    display: this.overlaysVisible ? 'block' : 'none'
                });
                if (kind === 'text') {
                    box.style.border = '1px solid #0d9488';
                    box.style.backgroundColor = 'rgba(13,148,136,.08)';
                }
                this.canvasContainer.appendChild(box);
            };
            this.overlayBoxes.forEach(rect => addBox(rect, 'text'));
            if (this.faceCoords) addBox(this.faceCoords, 'face');
        };
        if (this.imgElement.complete) draw();
        else this.imgElement.addEventListener('load', draw, { once: true });
    }

    updateTransform() {
        if (this.canvasContainer) {
            this.canvasContainer.style.transform = `translate(${this.panX}px, ${this.panY}px) scale(${this.zoomLevel}) rotate(${this.rotation}deg)`;
        }
    }
}

window.DocumentViewer = DocumentViewer;
