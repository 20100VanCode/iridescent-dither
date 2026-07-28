(() => {
  const dropzone = document.getElementById('dropzone');
  const dropzoneText = document.getElementById('dropzone-text');
  const fileInput = document.getElementById('file-input');

  const uploadPanel = document.getElementById('upload-panel');
  const paramsPanel = document.getElementById('params-panel');
  const progressPanel = document.getElementById('progress-panel');
  const errorPanel = document.getElementById('error-panel');
  const resultPanel = document.getElementById('result-panel');

  const levelsInput = document.getElementById('levels');
  const levelsValue = document.getElementById('levels-value');
  const scaleInput = document.getElementById('scale');
  const scaleValue = document.getElementById('scale-value');
  const crfInput = document.getElementById('crf');
  const crfValue = document.getElementById('crf-value');
  const bayerGroup = document.getElementById('bayer-group');
  const bayerValue = document.getElementById('bayer-value');

  const processBtn = document.getElementById('process-btn');
  const progressFill = document.getElementById('progress-fill');
  const progressPct = document.getElementById('progress-pct');
  const progressStatus = document.getElementById('progress-status');
  const errorText = document.getElementById('error-text');
  const retryBtn = document.getElementById('retry-btn');
  const anotherBtn = document.getElementById('another-btn');

  const videoOriginal = document.getElementById('video-original');
  const videoResult = document.getElementById('video-result');
  const downloadLink = document.getElementById('download-link');

  let selectedFile = null;
  let bayerSize = 4;
  let pollTimer = null;

  function showOnly(panel) {
    [uploadPanel, paramsPanel, progressPanel, errorPanel, resultPanel].forEach(p => {
      p.hidden = (p !== panel && p !== uploadPanel);
    });
    // Upload panel stays visible except during progress/result
    uploadPanel.hidden = (panel === progressPanel || panel === resultPanel);
  }

  function resetToUpload() {
    selectedFile = null;
    fileInput.value = '';
    dropzoneText.textContent = 'Dépose une vidéo ici, ou clique pour en choisir une';
    paramsPanel.hidden = true;
    progressPanel.hidden = true;
    errorPanel.hidden = true;
    resultPanel.hidden = true;
    uploadPanel.hidden = false;
    if (pollTimer) clearInterval(pollTimer);
  }

  function onFileChosen(file) {
    if (!file) return;
    selectedFile = file;
    dropzoneText.textContent = file.name;
    paramsPanel.hidden = false;
    errorPanel.hidden = true;
    resultPanel.hidden = true;
    paramsPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  fileInput.addEventListener('change', (e) => onFileChosen(e.target.files[0]));

  dropzone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropzone.classList.add('dragover');
  });
  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
  dropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
    const file = e.dataTransfer.files[0];
    if (file) onFileChosen(file);
  });

  levelsInput.addEventListener('input', () => {
    levelsValue.textContent = levelsInput.value;
  });
  scaleInput.addEventListener('input', () => {
    scaleValue.textContent = `${scaleInput.value}%`;
  });
  crfInput.addEventListener('input', () => {
    crfValue.textContent = crfInput.value;
  });

  bayerGroup.querySelectorAll('.segment').forEach(btn => {
    btn.addEventListener('click', () => {
      bayerGroup.querySelectorAll('.segment').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      bayerSize = parseInt(btn.dataset.value, 10);
      bayerValue.textContent = `${bayerSize}×${bayerSize}`;
    });
  });

  processBtn.addEventListener('click', () => {
    if (!selectedFile) return;
    startProcessing();
  });

  retryBtn.addEventListener('click', () => {
    errorPanel.hidden = true;
    paramsPanel.hidden = false;
  });

  anotherBtn.addEventListener('click', resetToUpload);

  function startProcessing() {
    paramsPanel.hidden = true;
    errorPanel.hidden = true;
    resultPanel.hidden = true;
    progressPanel.hidden = false;
    progressFill.style.width = '0%';
    progressPct.textContent = '0%';
    progressStatus.textContent = 'Envoi de la vidéo…';

    videoOriginal.src = URL.createObjectURL(selectedFile);

    const formData = new FormData();
    formData.append('video', selectedFile);
    formData.append('levels', levelsInput.value);
    formData.append('bayer', bayerSize);
    formData.append('scale', (parseInt(scaleInput.value, 10) / 100).toString());
    formData.append('crf', crfInput.value);

    fetch('/api/process', { method: 'POST', body: formData })
      .then(async (res) => {
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Erreur inconnue.');
        pollStatus(data.job_id);
      })
      .catch((err) => showError(err.message));
  }

  function pollStatus(jobId) {
    progressStatus.textContent = 'Traitement en cours…';
    pollTimer = setInterval(() => {
      fetch(`/api/status/${jobId}`)
        .then(async (res) => {
          const data = await res.json();
          if (!res.ok) throw new Error(data.error || 'Erreur de suivi.');

          progressFill.style.width = `${data.progress}%`;
          progressPct.textContent = `${data.progress}%`;

          if (data.status === 'done') {
            clearInterval(pollTimer);
            finishWithResult(jobId);
          } else if (data.status === 'error') {
            clearInterval(pollTimer);
            showError(data.error || 'Le traitement a échoué.');
          }
        })
        .catch((err) => {
          clearInterval(pollTimer);
          showError(err.message);
        });
    }, 700);
  }

  function finishWithResult(jobId) {
    progressPanel.hidden = true;
    resultPanel.hidden = false;
    const resultUrl = `/api/result/${jobId}`;
    videoResult.src = resultUrl;
    downloadLink.href = resultUrl;
  }

  function showError(message) {
    progressPanel.hidden = true;
    errorPanel.hidden = false;
    errorText.textContent = message;
  }
})();
