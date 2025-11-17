document.addEventListener("DOMContentLoaded", () => {
  const reviewForm = document.getElementById("review-form");
  const submitBtn = document.getElementById("submit-btn");
  const btnText = document.querySelector(".btn-text");
  const loader = document.getElementById("loader");
  const resultsContainer = document.getElementById("results-container");

  reviewForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    // 1. Get the values from the form
    const repo_url = document.getElementById("repo_url").value;
    const pr_number = parseInt(document.getElementById("pr_number").value, 10);

    // 2. Set the UI to "loading" state
    btnText.textContent = "Analyzing...";
    submitBtn.disabled = true;
    loader.style.display = "block";
    resultsContainer.innerHTML = ""; // Clear old results

    try {
      // 3. Call the /analyze-pr endpoint (our API's "front door")
      const analyzeResponse = await fetch("/analyze-pr", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ repo_url, pr_number }),
      });

      if (!analyzeResponse.ok) {
        throw new Error(`HTTP error! Status: ${analyzeResponse.status}`);
      }

      const analyzeData = await analyzeResponse.json();
      const taskId = analyzeData.task_id;

      // 4. Start polling for the results
      pollForResult(taskId);
    } catch (error) {
      console.error("Error starting analysis:", error);
      displayError(
        "Failed to start analysis. Check the console and server logs."
      );
      resetUI();
    }
  });

  async function pollForResult(taskId) {
    try {
      const resultsResponse = await fetch(`/results/${taskId}`);
      const data = await resultsResponse.json();

      // Check if the task is finished
      if (data.status === "completed" || data.status === "failed") {
        // 5. Success! Display the results
        displayResults(data);
        resetUI();
      } else {
        // 6. Not done yet, check again in 3 seconds
        setTimeout(() => pollForResult(taskId), 3000);
      }
    } catch (error) {
      console.error("Error polling for results:", error);
      displayError("Failed to fetch results. Check the console.");
      resetUI();
    }
  }

  function displayResults(data) {
    loader.style.display = "none";
    resultsContainer.innerHTML = "";

    if (
      data.status === "failed" ||
      (data.results && data.results.status === "error")
    ) {
      const errorMessage =
        data.results?.message?.error || "An unknown error occurred.";
      displayError(errorMessage);
      return;
    }

    const analysis = data.results.analysis;

    // If the AI finds no issues, it's still a success.
    if (!analysis || !analysis.files || analysis.files.length === 0) {
      resultsContainer.innerHTML = `
                <div class="result-summary">
                    <h3>Analysis Complete</h3>
                    <p><strong>Result:</strong> The AI found no issues to report.</p>
                </div>`;
      return;
    }

    // Build the HTML for the summary and all the file issues
    let html = '<div class="result-summary">';
    html += `<h3>Analysis Summary</h3>`;
    html += `<p><strong>Total Files Analyzed:</strong> ${analysis.summary.total_files}</p>`;
    html += `<p><strong>Total Issues Found:</strong> ${analysis.summary.total_issues}</p>`;
    html += `<p><strong>Critical Issues:</strong> ${analysis.summary.total_issues}</p>`;
    html += "</div>";

    analysis.files.forEach((file) => {
      html += `<div class="result-file">`;
      html += `<h3>File: <code>${file.name}</code></h3>`;

      if (file.issues.length === 0) {
        html += `<div class="issue"><p>No issues found in this file.</p></div>`;
      } else {
        file.issues.forEach((issue) => {
          html += `
                        <div class="issue">
                            <p><strong>Line:</strong> <code>${issue.line}</code></p>
                            <p><strong>Type:</strong> <code>${issue.type}</code></p>
                            <p><strong>Description:</strong> ${issue.description}</p>
                            <p><strong>Suggestion:</strong> ${issue.suggestion}</p>
                        </div>`;
        });
      }
      html += `</div>`;
    });

    resultsContainer.innerHTML = html;
  }

  // red error box
  function displayError(message) {
    loader.style.display = "none";
    resultsContainer.innerHTML = `<div class="result-error">${message}</div>`;
  }

  // reset the button and text
  function resetUI() {
    btnText.textContent = "Start Review";
    submitBtn.disabled = false;
  }
});
