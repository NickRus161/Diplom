const bootstrap = window.MEDIAFORGE_BOOTSTRAP || { formats: {} };
const formats = bootstrap.formats;

const form = document.getElementById("uploadForm");
const fileInput = document.getElementById("fileInput");
const targetFormat = document.getElementById("targetFormat");
const fileName = document.getElementById("fileName");
const fileCategory = document.getElementById("fileCategory");
const flash = document.getElementById("flash");
const submitButton = document.getElementById("submitButton");
const dropzone = document.getElementById("dropzone");
const jobsGrid = document.getElementById("jobsGrid");
const emptyState = document.getElementById("emptyState");

const summaryNodes = {
    totalJobs: document.getElementById("totalJobs"),
    activeJobs: document.getElementById("activeJobs"),
    successRate: document.getElementById("successRate"),
};

function formatStatus(status) {
    const labels = {
        queued: "В очереди",
        processing: "Обработка",
        completed: "Готово",
        failed: "Ошибка",
    };
    return labels[status] || status;
}

function humanSize(bytes) {
    if (!bytes && bytes !== 0) {
        return "—";
    }

    const units = ["Б", "КБ", "МБ", "ГБ"];
    let size = bytes;
    let index = 0;

    while (size >= 1024 && index < units.length - 1) {
        size /= 1024;
        index += 1;
    }

    return `${size.toFixed(size >= 10 || index === 0 ? 0 : 1)} ${units[index]}`;
}

function formatDate(value) {
    if (!value) {
        return "—";
    }

    return new Intl.DateTimeFormat("ru-RU", {
        dateStyle: "short",
        timeStyle: "short",
    }).format(new Date(value));
}

function showFlash(message, type = "success") {
    flash.hidden = false;
    flash.className = `flash is-${type}`;
    flash.textContent = message;
}

function hideFlash() {
    flash.hidden = true;
    flash.textContent = "";
    flash.className = "flash";
}

function fillTargetOptions(extension) {
    const normalized = extension.toLowerCase();
    const category = Object.entries(formats).find(([, collection]) => normalized in collection)?.[0];

    targetFormat.innerHTML = "";
    targetFormat.disabled = !category;

    if (!category) {
        targetFormat.innerHTML = `<option value="">Форматы недоступны</option>`;
        fileCategory.textContent = "не поддерживается";
        return;
    }

    fileCategory.textContent = category;

    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "Выберите формат назначения";
    targetFormat.append(placeholder);

    Object.entries(formats[category]).forEach(([format, meta]) => {
        if (format === normalized) {
            return;
        }

        const option = document.createElement("option");
        option.value = format;
        option.textContent = `${meta.label} — ${meta.description}`;
        targetFormat.append(option);
    });
}

function onFileSelected(file) {
    if (!file) {
        fileName.textContent = "ещё не выбран";
        fileCategory.textContent = "будет определён автоматически";
        targetFormat.innerHTML = `<option value="">Сначала выберите файл</option>`;
        targetFormat.disabled = true;
        return;
    }

    fileName.textContent = `${file.name} • ${humanSize(file.size)}`;
    const extension = file.name.split(".").pop() || "";
    fillTargetOptions(extension);
}

function createJobCard(job) {
    const card = document.createElement("article");
    card.className = "job-card";
    card.innerHTML = `
        <div class="job-card__header">
            <div>
                <p class="meta-label">Задача #${job.id.slice(0, 8)}</p>
                <h3 class="job-card__title">${job.original_name}</h3>
            </div>
            <span class="status-pill status-pill--${job.status}">${formatStatus(job.status)}</span>
        </div>
        <div class="job-card__meta">
            <span>Категория: <strong>${job.category}</strong></span>
            <span>Маршрут: <strong>${job.source_format.toUpperCase()} → ${job.target_format.toUpperCase()}</strong></span>
            <span>Размер: <strong>${humanSize(job.file_size)}</strong>${job.output_size ? ` → <strong>${humanSize(job.output_size)}</strong>` : ""}</span>
            <span>Создано: <strong>${formatDate(job.created_at)}</strong></span>
            <span>Время обработки: <strong>${job.duration_seconds ? `${job.duration_seconds} сек` : "—"}</strong></span>
            ${job.error_message ? `<span>Причина: <strong>${job.error_message}</strong></span>` : ""}
        </div>
        <div class="job-card__footer">
            <span class="job-card__meta">Статус обновляется автоматически</span>
            ${job.download_url ? `<a class="job-card__link" href="${job.download_url}">Скачать</a>` : ""}
        </div>
    `;
    return card;
}

async function refreshSummary() {
    const response = await fetch("/api/summary");
    const summary = await response.json();
    summaryNodes.totalJobs.textContent = summary.total_jobs;
    summaryNodes.activeJobs.textContent = summary.processing_jobs;
    summaryNodes.successRate.textContent = `${summary.success_rate}%`;
}

async function refreshJobs() {
    const response = await fetch("/api/jobs");
    const jobs = await response.json();

    jobsGrid.innerHTML = "";
    emptyState.hidden = jobs.length > 0;
    jobs.forEach((job) => jobsGrid.append(createJobCard(job)));
}

async function refreshDashboard() {
    try {
        await Promise.all([refreshSummary(), refreshJobs()]);
    } catch (error) {
        console.error("Не удалось обновить интерфейс", error);
    }
}

fileInput.addEventListener("change", () => {
    hideFlash();
    onFileSelected(fileInput.files[0]);
});

dropzone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropzone.classList.add("is-dragover");
});

dropzone.addEventListener("click", () => {
    fileInput.click();
});

dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("is-dragover");
});

dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropzone.classList.remove("is-dragover");

    const [file] = event.dataTransfer.files;
    if (file) {
        fileInput.files = event.dataTransfer.files;
        onFileSelected(file);
    }
});

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideFlash();

    const file = fileInput.files[0];
    if (!file) {
        showFlash("Сначала выберите файл для конвертации.", "error");
        return;
    }

    if (!targetFormat.value) {
        showFlash("Выберите формат назначения.", "error");
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Обработка...";

    const payload = new FormData();
    payload.append("file", file);
    payload.append("target_format", targetFormat.value);

    try {
        const response = await fetch("/api/jobs", {
            method: "POST",
            body: payload,
        });
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Не удалось создать задачу.");
        }

        showFlash("Задача создана. История будет обновлена автоматически.", "success");
        form.reset();
        onFileSelected(null);
        await refreshDashboard();
    } catch (error) {
        showFlash(error.message || "Во время отправки произошла ошибка.", "error");
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Запустить конвертацию";
    }
});

refreshDashboard();
window.setInterval(refreshDashboard, 3000);
