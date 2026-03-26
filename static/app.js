function buildProjection(totalClasses, attendedClasses, extraTotal, extraAttended, label) {
    const newTotal = totalClasses + extraTotal;
    const newAttended = attendedClasses + extraAttended;
    return {
        label,
        value: ((newAttended / newTotal) * 100).toFixed(2),
    };
}

function classesNeededForTarget(totalClasses, attendedClasses, targetPercentage) {
    const currentPercentage = (attendedClasses / totalClasses) * 100;
    if (currentPercentage >= targetPercentage) {
        return 0;
    }

    const targetRatio = targetPercentage / 100;
    return Math.ceil(
        ((targetRatio * totalClasses) - attendedClasses) / (1 - targetRatio)
    );
}

function calculateAttendance(totalClasses, attendedClasses, targetPercentage) {
    const absentClasses = totalClasses - attendedClasses;
    const currentPercentage = Number(((attendedClasses / totalClasses) * 100).toFixed(2));
    const targetRatio = targetPercentage / 100;
    const classesNeeded = classesNeededForTarget(totalClasses, attendedClasses, targetPercentage);
    const maxMissable = Math.max(
        Math.floor((attendedClasses / targetRatio) - totalClasses),
        0
    );

    return {
        currentPercentage,
        absentClasses,
        classesNeeded,
        maxMissable,
        isSafe: currentPercentage >= targetPercentage,
        targetPercentage: Number(targetPercentage.toFixed(2)),
        attendanceGap: Number((targetPercentage - currentPercentage).toFixed(2)),
        nextAttend: Number((((attendedClasses + 1) / (totalClasses + 1)) * 100).toFixed(2)),
        nextMiss: Number(((attendedClasses / (totalClasses + 1)) * 100).toFixed(2)),
        projections: [
            buildProjection(totalClasses, attendedClasses, 3, 3, "Attend next 3 classes"),
            buildProjection(totalClasses, attendedClasses, 5, 5, "Attend next 5 classes"),
            buildProjection(totalClasses, attendedClasses, 3, 0, "Miss next 3 classes"),
            buildProjection(totalClasses, attendedClasses, 5, 0, "Miss next 5 classes"),
        ],
        milestones: [75, 80, 85, 90].map((target) => ({
            target,
            classesNeeded: classesNeededForTarget(totalClasses, attendedClasses, target),
        })),
        summary: currentPercentage >= targetPercentage
            ? `You are safely above your target of ${targetPercentage.toFixed(2)}%.`
            : `You are currently below your target of ${targetPercentage.toFixed(2)}%.`,
        actionText: currentPercentage >= targetPercentage
            ? `You can miss ${maxMissable} more classes before dropping below target.`
            : `Attend the next ${classesNeeded} classes in a row to recover.`,
        statusNote: currentPercentage >= targetPercentage
            ? "Your attendance is in the safe zone right now."
            : "You need a short attendance streak to get back on track.",
    };
}

function setText(id, value) {
    document.getElementById(id).textContent = value;
}

function animateCount(elementId, finalText) {
    const element = document.getElementById(elementId);
    if (!element) {
        return;
    }

    const numericValue = Number.parseFloat(String(finalText).replace("%", ""));
    if (!Number.isFinite(numericValue)) {
        element.textContent = finalText;
        return;
    }

    const suffix = String(finalText).includes("%") ? "%" : "";
    const duration = 700;
    const start = performance.now();

    function frame(now) {
        const progress = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        const current = numericValue * eased;
        const isIntegerTarget = Number.isInteger(numericValue) && !suffix;

        element.textContent = isIntegerTarget
            ? `${Math.round(current)}${suffix}`
            : `${current.toFixed(2)}${suffix}`;

        if (progress < 1) {
            requestAnimationFrame(frame);
        } else {
            element.textContent = finalText;
        }
    }

    requestAnimationFrame(frame);
}

function renderCards(containerId, items, renderer) {
    const container = document.getElementById(containerId);
    container.innerHTML = "";

    items.forEach((item) => {
        const article = document.createElement("article");
        article.className = "projection-item";
        article.innerHTML = renderer(item);
        container.appendChild(article);
    });
}

function escapeHtml(value) {
    return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}

function collectSubjects(formElement) {
    return [
        { name: "PST", total: Number(formElement.pst_total.value || 0), attended: Number(formElement.pst_attended.value || 0) },
        { name: "GRE", total: Number(formElement.gre_total.value || 0), attended: Number(formElement.gre_attended.value || 0) },
        { name: "Health", total: Number(formElement.health_total.value || 0), attended: Number(formElement.health_attended.value || 0) },
    ];
}

function updateCombinedTotals() {
    const subjects = collectSubjects(form);
    const hasSubjectValue = subjects.some((subject) => subject.total || subject.attended);

    if (!hasSubjectValue) {
        return;
    }

    const totalClasses = subjects.reduce((sum, subject) => sum + subject.total, 0);
    const attendedClasses = subjects.reduce((sum, subject) => sum + subject.attended, 0);

    form.total_classes.value = totalClasses || "";
    form.attended_classes.value = attendedClasses || "";
}

const form = document.getElementById("attendance-form");
const errorBox = document.getElementById("error-box");
const resultsShell = document.getElementById("results-shell");
const statusBanner = document.getElementById("status-banner");
const submitButton = form.querySelector("[data-submit-button]");
const feedbackForm = document.getElementById("feedback-form");
const feedbackPreview = document.getElementById("feedback-preview");
const feedbackSuccess = document.getElementById("feedback-success");

function renderFeedbackPreview(feedback) {
    if (!feedback) {
        feedbackPreview.innerHTML = "<p>No feedback saved yet.</p>";
        return;
    }

    feedbackPreview.innerHTML = `
        <p><strong>${escapeHtml(feedback.userName || "Anonymous")}</strong></p>
        <p>Type: ${escapeHtml(feedback.feedbackType || "General")}</p>
        <p>Rating: ${escapeHtml(feedback.rating)}/5</p>
        <p>Mood: ${escapeHtml(feedback.mood || "Happy")}</p>
        <p>Recommend: ${escapeHtml(feedback.recommend || "Yes")}</p>
        <p>${escapeHtml(feedback.message || "No message added.")}</p>
    `;
}

async function loadLatestFeedback() {
    try {
        const response = await window.fetch("/api/feedback/latest");
        if (!response.ok) {
            throw new Error("Unable to load feedback.");
        }

        const payload = await response.json();
        renderFeedbackPreview(payload.feedback);
    } catch (error) {
        const raw = window.localStorage.getItem("attendance_feedback");
        const fallbackFeedback = raw ? JSON.parse(raw) : null;
        renderFeedbackPreview(fallbackFeedback);
    }
}

form.querySelectorAll(".subject-row input").forEach((input) => {
    input.addEventListener("input", updateCombinedTotals);
});

document.querySelectorAll("[data-jump-target]").forEach((button) => {
    button.addEventListener("click", () => {
        const target = document.getElementById(button.dataset.jumpTarget);
        if (target) {
            target.scrollIntoView({ behavior: "smooth", block: "start" });
            target.classList.add("spotlight");
            window.setTimeout(() => target.classList.remove("spotlight"), 1100);
        }
    });
});

document.querySelectorAll(".showcase-grid, .results-shell, .feedback-layout").forEach((section) => {
    section.classList.add("scroll-reveal");
});

const revealObserver = new IntersectionObserver(
    (entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add("is-visible");
            }
        });
    },
    { threshold: 0.18 }
);

document.querySelectorAll(".scroll-reveal").forEach((section) => {
    revealObserver.observe(section);
});

form.addEventListener("submit", (event) => {
    event.preventDefault();
    errorBox.hidden = true;
    form.classList.add("is-loading");
    submitButton.disabled = true;

    window.setTimeout(() => {
        try {
            const totalClasses = Number(form.total_classes.value);
            const attendedClasses = Number(form.attended_classes.value);
            const targetPercentage = Number(form.target_percentage.value);
            const subjects = collectSubjects(form);

            if (!Number.isFinite(totalClasses) || totalClasses <= 0) {
                throw new Error("Total classes must be greater than 0.");
            }
            if (!Number.isFinite(attendedClasses) || attendedClasses < 0) {
                throw new Error("Attended classes cannot be negative.");
            }
            if (attendedClasses > totalClasses) {
                throw new Error("Attended classes cannot be more than total classes.");
            }
            if (!Number.isFinite(targetPercentage) || targetPercentage < 1 || targetPercentage >= 100) {
                throw new Error("Target percentage must be between 1 and 99.99.");
            }

            const result = calculateAttendance(totalClasses, attendedClasses, targetPercentage);

            setText("hero-target", `${result.targetPercentage}%`);
            setText("summary-text", result.summary);
            setText("action-text", result.actionText);
            setText("status-note", result.statusNote);
            animateCount("current-score", `${result.currentPercentage}%`);
            animateCount("metric-current", `${result.currentPercentage}%`);
            animateCount("metric-missed", String(result.absentClasses));
            animateCount("metric-needed", String(result.classesNeeded));
            animateCount("metric-safe-miss", String(result.maxMissable));
            setText("next-attend", `${result.nextAttend}%`);
            setText("next-miss", `${result.nextMiss}%`);
            setText("target-label", `Target: ${result.targetPercentage}%`);

            const gapLabel = result.attendanceGap > 0
                ? `Need ${result.attendanceGap}%`
                : `Above by ${Math.abs(result.attendanceGap)}%`;
            setText("gap-label", gapLabel);

            const progressFill = document.getElementById("progress-fill");
            progressFill.style.width = `${Math.min(result.currentPercentage, 100)}%`;
            progressFill.className = result.isSafe ? "progress-fill" : "progress-fill warn";

            statusBanner.className = result.isSafe
                ? "status-banner safe"
                : "status-banner alert";

            renderCards(
                "subject-grid-results",
                subjects.filter((subject) => subject.total > 0),
                (subject) => {
                    const percentage = ((subject.attended / subject.total) * 100).toFixed(2);
                    return `<p>${subject.name}</p><strong>${percentage}%</strong><small>${subject.attended}/${subject.total} attended</small>`;
                }
            );

            renderCards(
                "projection-grid",
                result.projections,
                (item) => `<p>${item.label}</p><strong>${item.value}%</strong>`
            );

            renderCards(
                "milestone-grid",
                result.milestones,
                (item) => `<p>Reach ${item.target}%</p><strong>${item.classesNeeded}</strong><small>continuous classes needed</small>`
            );

            resultsShell.hidden = false;
        } catch (error) {
            errorBox.textContent = error.message;
            errorBox.hidden = false;
            resultsShell.hidden = true;
        } finally {
            form.classList.remove("is-loading");
            submitButton.disabled = false;
        }
    }, 300);
});

feedbackForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const payload = {
        userName: feedbackForm.user_name.value.trim(),
        feedbackType: feedbackForm.feedback_type.value,
        rating: feedbackForm.rating.value,
        mood: feedbackForm.mood.value,
        recommend: feedbackForm.recommend.value,
        message: feedbackForm.message.value.trim(),
    };

    try {
        const response = await window.fetch("/api/feedback", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify(payload),
        });
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Unable to save feedback.");
        }

        window.localStorage.setItem("attendance_feedback", JSON.stringify(data.feedback));
        renderFeedbackPreview(data.feedback);
        feedbackSuccess.textContent = "Feedback saved to PostgreSQL. Thank you.";
        feedbackSuccess.hidden = false;
        feedbackForm.reset();
        feedbackForm.querySelector('input[name="feedback_type"][value="Design"]').checked = true;
        feedbackForm.querySelector('input[name="rating"][value="5"]').checked = true;
        feedbackForm.querySelector('input[name="mood"][value="Excited"]').checked = true;
        feedbackForm.querySelector('input[name="recommend"][value="Yes"]').checked = true;
    } catch (error) {
        feedbackSuccess.textContent = error.message;
        feedbackSuccess.hidden = false;
    }

    window.setTimeout(() => {
        feedbackSuccess.hidden = true;
    }, 2400);
});

loadLatestFeedback();
