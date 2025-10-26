document.addEventListener('DOMContentLoaded', function() {
  const form = document.getElementById('convertForm');
  const fileInput = document.getElementById('fileInput');
  const fileLabel = document.querySelector('.file-label');
  const conversionOptions = document.querySelectorAll('.conversion-option');
  const conversionType = document.getElementById('conversionType');
  const convertBtn = document.getElementById('convertBtn');
  const progressContainer = document.getElementById('progressContainer');
  const progressFill = document.getElementById('progressFill');
  const progressPercent = document.getElementById('progressPercent');
  const progressStatus = document.getElementById('progressStatus');
  const successMessage = document.getElementById('successMessage');
  const errorMessage = document.getElementById('errorMessage');
  const errorText = document.getElementById('errorText');
  const downloadLink = document.getElementById('downloadLink');
  
  let currentJobId = null;

  // Mobile detection
  const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);

  // Update file label when a file is selected
  fileInput.addEventListener('change', function() {
    if (this.files.length > 0) {
      const file = this.files[0];
      const fileName = file.name;
      const fileLabelText = fileLabel.querySelector('.file-label-text');
      fileLabelText.textContent = fileName;
      
      // Update icon based on file type
      const fileIcon = fileLabel.querySelector('i');
      if (fileName.toLowerCase().endsWith('.pdf')) {
        fileIcon.className = 'fas fa-file-pdf';
      } else if (fileName.toLowerCase().endsWith('.docx')) {
        fileIcon.className = 'fas fa-file-word';
      } else {
        fileIcon.className = 'fas fa-file';
      }
      
      // Hide any previous messages
      hideMessages();
      
      // Log file info for debugging
      console.log('File selected:', {
        name: fileName,
        type: file.type,
        size: file.size,
        isMobile: isMobile
      });
    }
  });
  
  // Handle conversion type selection
  conversionOptions.forEach(option => {
    option.addEventListener('click', function() {
      conversionOptions.forEach(opt => opt.classList.remove('active'));
      this.classList.add('active');
      conversionType.value = this.getAttribute('data-value');
      
      // Hide any previous messages
      hideMessages();
    });
    
    // Add touch feedback for mobile
    option.addEventListener('touchstart', function() {
      this.style.transform = 'scale(0.95)';
    });
    
    option.addEventListener('touchend', function() {
      this.style.transform = 'scale(1)';
    });
  });
  
  // Form submission
  form.addEventListener('submit', async function(e) {
    e.preventDefault();
    
    if (!fileInput.files.length) {
      showError('Please select a file to convert.');
      return;
    }

    try {
      // Hide any previous messages
      hideMessages();
      
      // Disable the convert button
      convertBtn.disabled = true;
      convertBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Uploading...';

      // Upload file
      const formData = new FormData();
      formData.append('file', fileInput.files[0]);

      const uploadResponse = await fetch('/api/upload', {
        method: 'POST',
        body: formData
      });

      const uploadResult = await uploadResponse.json();
      
      if (!uploadResponse.ok) {
        throw new Error(uploadResult.error || 'Upload failed');
      }

      currentJobId = uploadResult.job_id;

      // Start conversion
      convertBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Converting...';
      
      const convertResponse = await fetch('/api/convert', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          job_id: currentJobId,
          conversion_type: document.querySelector('.conversion-option.active').getAttribute('data-value')
        })
      });

      const convertResult = await convertResponse.json();
      
      if (!convertResponse.ok) {
        throw new Error(convertResult.error || 'Conversion failed');
      }

      // Show progress and poll for updates
      progressContainer.style.display = 'block';
      await pollProgress(currentJobId);

    } catch (error) {
      showError('Error: ' + error.message);
      resetForm();
    }
  });

  // Poll for conversion progress
  async function pollProgress(jobId) {
    const checkProgress = async () => {
      try {
        const response = await fetch(`/api/progress/${jobId}`);
        const progress = await response.json();
        
        progressFill.style.width = progress.progress + '%';
        progressPercent.textContent = progress.progress + '%';
        progressStatus.textContent = progress.status;

        if (progress.progress >= 100) {
          // Conversion complete
          setTimeout(() => {
            progressContainer.style.display = 'none';
            showSuccess();
            convertBtn.disabled = false;
            convertBtn.innerHTML = '<i class="fas fa-sync-alt"></i> Convert Another File';
          }, 1000);
        } else if (progress.progress === 0 && progress.status.includes('Error')) {
          throw new Error(progress.status);
        } else {
          // Continue polling
          setTimeout(checkProgress, 1000);
        }
      } catch (error) {
        showError('Conversion error: ' + error.message);
        resetForm();
      }
    };

    await checkProgress();
  }

  // Show success message
  function showSuccess() {
    successMessage.style.display = 'block';
    downloadLink.href = `/api/download/${currentJobId}`;
    errorMessage.style.display = 'none';
    
    // Auto-scroll to download button on mobile
    if (isMobile) {
      successMessage.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  // Show error message
  function showError(message) {
    errorMessage.style.display = 'block';
    errorText.textContent = message;
    successMessage.style.display = 'none';
    
    // Auto-scroll to error message on mobile
    if (isMobile) {
      errorMessage.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  // Hide all messages
  function hideMessages() {
    successMessage.style.display = 'none';
    errorMessage.style.display = 'none';
  }

  // Reset form to initial state
  function resetForm() {
    convertBtn.disabled = false;
    convertBtn.innerHTML = '<i class="fas fa-sync-alt"></i> Convert Now';
    progressContainer.style.display = 'none';
    fileInput.value = '';
    
    // Reset file label
    const fileLabelText = document.querySelector('.file-label-text');
    const fileIcon = document.querySelector('.file-label i');
    fileLabelText.textContent = 'Choose a file';
    fileIcon.className = 'fas fa-cloud-upload-alt';
  }

  // Handle download link click
  downloadLink.addEventListener('click', function(e) {
    if (!this.href || this.href === '#') {
      e.preventDefault();
      showError('No file available for download.');
    }
  });

  // Mobile-specific enhancements
  if (isMobile) {
    // Add mobile-specific classes
    document.body.classList.add('mobile-device');
    
    // Improve file input touch area
    fileLabel.style.cursor = 'pointer';
    
    // Prevent double-tap zoom
    fileLabel.addEventListener('touchstart', function(e) {
      if (e.touches.length > 1) {
        e.preventDefault();
      }
    });
    
    // Add visual feedback for file label touch
    fileLabel.addEventListener('touchstart', function() {
      this.style.backgroundColor = 'rgba(67, 97, 238, 0.1)';
    });
    
    fileLabel.addEventListener('touchend', function() {
      this.style.backgroundColor = '';
    });
  }

  // Auto-hide error messages after 5 seconds
  setInterval(() => {
    if (errorMessage.style.display === 'block') {
      errorMessage.style.display = 'none';
    }
  }, 5000);
});