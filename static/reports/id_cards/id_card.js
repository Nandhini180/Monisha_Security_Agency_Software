(function () {
    const workspace = document.querySelector('.id-card-workspace');
    const form = document.getElementById('id-card-form');
    const downloadButton = document.getElementById('download-pdf');
    const printButton = document.getElementById('print-card');
    const downloadFormat = document.getElementById('download-format');
    const companySelect = document.getElementById('company-template');
    const printLayout = document.getElementById('print-layout');
    const printScale = document.getElementById('print-scale');
    const printMargin = document.getElementById('print-margin');
    const sheet = document.querySelector('.card-sheet');
    const photoInput = form ? form.querySelector('input[name="photo"]') : null;

    if (!workspace || !form) {
        return;
    }

    const formatDate = function (value) {
        if (!value) {
            return '-';
        }
        const parts = value.split('-');
        if (parts.length !== 3) {
            return value;
        }
        return [parts[2], parts[1], parts[0]].join('-');
    };

    const setText = function (field, value) {
        document.querySelectorAll('[data-card-text="' + field + '"]').forEach(function (target) {
            const display = field.indexOf('date') !== -1 ? formatDate(value) : (value || '-');
            target.innerHTML = String(display).replace(/\n/g, '<br>');
        });
    };

    const setCompany = function (key) {
        const companies = window.ID_CARD_COMPANIES || {};
        const company = companies[key];
        if (!company || !sheet) {
            return;
        }

        sheet.classList.remove('card-tss', 'card-a9');
        if (key !== 'msa') {
            sheet.classList.add('card-' + key);
        }

        const logo = document.querySelector('[data-card-logo]');
        const sign = document.querySelector('[data-card-sign]');
        const title = document.querySelector('[data-card-company-name]');
        const subtitle = document.querySelector('[data-card-company-subtitle]');
        const phone = document.querySelector('[data-card-company-phone]');
        const email = document.querySelector('[data-card-company-email]');
        const officeLabel = document.querySelector('[data-card-office-label]');
        const office = form.querySelector('[name="office_address"]');

        if (logo && logo.tagName === 'IMG') {
            logo.src = company.logo;
            logo.alt = key.toUpperCase();
        }
        if (sign) {
            sign.src = company.sign;
        }
        if (title) {
            title.innerHTML = company.name.replace(/\n/g, '<br>');
        }
        if (subtitle) {
            subtitle.textContent = company.subtitle;
        }
        if (phone) {
            phone.textContent = company.phone;
        }
        if (email) {
            email.textContent = company.email;
        }
        if (officeLabel) {
            officeLabel.textContent = company.officeLabel || 'Head Office';
        }
        if (office) {
            office.value = company.officeAddress;
            setText('office_address', company.officeAddress);
        }
    };

    form.querySelectorAll('[data-card-field]').forEach(function (field) {
        field.addEventListener('input', function () {
            if (field.dataset.cardField === 'template_key') {
                setCompany(field.value);
                return;
            }
            if (field.dataset.cardField === 'print_layout') {
                document.body.dataset.printLayout = field.value || 'landscape';
                return;
            }
            setText(field.dataset.cardField, field.value);
        });
    });

    if (printLayout) {
        document.body.dataset.printLayout = printLayout.value || 'landscape';
        printLayout.addEventListener('change', function () {
            document.body.dataset.printLayout = printLayout.value || 'landscape';
            if (printScale && !printScale.dataset.touched) {
                printScale.value = '100';
                document.body.style.setProperty('--id-card-print-scale', String(Number(printScale.value) / 100));
            }
        });
    }

    if (printScale) {
        document.body.style.setProperty('--id-card-print-scale', String(Number(printScale.value || 100) / 100));
        printScale.addEventListener('input', function () {
            printScale.dataset.touched = '1';
            const value = Math.min(120, Math.max(50, Number(printScale.value || 100)));
            document.body.style.setProperty('--id-card-print-scale', String(value / 100));
        });
    }

    if (printMargin) {
        document.body.dataset.printMargin = printMargin.value || 'normal';
        printMargin.addEventListener('change', function () {
            document.body.dataset.printMargin = printMargin.value || 'normal';
        });
    }

    if (companySelect) {
        companySelect.addEventListener('change', function () {
            setCompany(companySelect.value);
        });
    }

    if (photoInput) {
        photoInput.addEventListener('change', function () {
            const file = photoInput.files && photoInput.files[0];
            if (!file) {
                return;
            }
            const photoFrame = document.querySelector('.photo-frame');
            let image = document.querySelector('[data-card-photo]');
            const placeholder = document.querySelector('[data-card-photo-placeholder]');
            if (!image && photoFrame) {
                image = document.createElement('img');
                image.setAttribute('data-card-photo', '');
                image.alt = 'Employee photo';
                photoFrame.appendChild(image);
            }
            if (placeholder) {
                placeholder.remove();
            }
            image.src = URL.createObjectURL(file);
        });
    }

    if (downloadButton) {
        downloadButton.addEventListener('click', function () {
            if (downloadFormat && downloadFormat.value === 'png') {
                if (!window.html2canvas || !sheet) {
                    window.print();
                    return;
                }
                window.html2canvas(sheet, {
                    backgroundColor: '#ffffff',
                    scale: 3,
                    useCORS: true
                }).then(function (canvas) {
                    const link = document.createElement('a');
                    link.download = ((form.querySelector('[name="employee_code"]') || {}).value || 'employee') + '-id-card.png';
                    link.href = canvas.toDataURL('image/png');
                    link.click();
                });
                return;
            }
            const downloadUrl = workspace.dataset.downloadUrl || window.location.pathname;
            const params = new URLSearchParams(new FormData(form));
            params.set('download', '1');
            params.set('layout', printLayout ? printLayout.value : 'landscape');
            params.delete('csrfmiddlewaretoken');
            params.delete('photo');
            const startDownload = function () {
                window.location.href = downloadUrl + '?' + params.toString();
            };
            if (photoInput && photoInput.files && photoInput.files[0]) {
                downloadButton.disabled = true;
                downloadButton.textContent = 'Saving Photo...';
                fetch(window.location.pathname, {
                    method: 'POST',
                    body: new FormData(form),
                    credentials: 'same-origin'
                }).then(function (response) {
                    if (!response.ok) {
                        throw new Error('Unable to save photo before download.');
                    }
                    startDownload();
                }).catch(function () {
                    form.submit();
                }).finally(function () {
                    downloadButton.disabled = false;
                    downloadButton.textContent = 'Download PDF';
                });
                return;
            }
            startDownload();
        });
    }

    if (printButton) {
        printButton.addEventListener('click', function () {
            document.body.dataset.printLayout = printLayout ? printLayout.value : 'landscape';
            window.print();
        });
    }
}());
