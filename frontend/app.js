function feedback(id, state, text) {
  const element = document.getElementById(id);
  element.className = `feedback ${state}`;
  element.innerText = text;
}
async function readAnswerStream(response, onEvent, signal) {
  if (!response.body) throw new Error("Streaming is unavailable");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let completed = false;
  let cancelled = false;
  const cancelReader = async () => {
    if (cancelled) return;
    cancelled = true;
    try { await reader.cancel(); } catch (_) {}
  };
  const onAbort = () => { void cancelReader(); };
  signal?.addEventListener("abort", onAbort, { once: true });
  try {
    while (true) {
      signal?.throwIfAborted();
      const { value, done } = await reader.read();
      signal?.throwIfAborted();
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true });
      let newline;
      while ((newline = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, newline);
        buffer = buffer.slice(newline + 1);
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (completed) throw new Error("Unexpected event after completion");
        if (event.type === "error") {
          const error = new Error(event.message);
          error.fromAnswerStream = true;
          throw error;
        }
        onEvent(event);
        if (event.type === "done") completed = true;
      }
      if (done) break;
    }
    if (buffer.trim() || !completed) throw new Error("The answer stream ended unexpectedly");
  } finally {
    signal?.removeEventListener("abort", onAbort);
    await cancelReader();
    reader.releaseLock();
  }
}

function sourceLabel(source) {
  const file = source.file || "Unknown document";
  const page = recordedPage(source.page);
  return page === null ? file : `${file} - page ${page}`;
}

function recordedPage(page) {
  if (page === null || page === undefined) return null;
  const value = String(page).trim();
  return !value || value.toLowerCase() === "unknown" ? null : value;
}

function canPreview(file) {
  return typeof file === "string" && /\.(pdf|txt)$/i.test(file);
}

function sourceEntry(source) {
  const entry = document.createElement("details");
  entry.className = "source-entry";
  const summary = document.createElement("summary");
  summary.innerText = sourceLabel(source);
  summary.addEventListener("click", () => openInspector(source.file, source.page, summary));
  entry.appendChild(summary);
  const page = recordedPage(source.page);
  const metadata = document.createElement("p");
  metadata.innerText = page === null ? "Page not recorded." : `Recorded page: ${page}`;
  entry.appendChild(metadata);
  if (canPreview(source.file)) {
    const number = Number(page);
    const jumpsToPage = /\.pdf$/i.test(source.file) && page !== null && Number.isInteger(number) && number > 0;
    entry.appendChild(previewLink(source.file, page, jumpsToPage ? `Open original at page ${page} ↗` : "Open original ↗", false));
    if (page !== null && !jumpsToPage) {
      const hint = document.createElement("p");
      hint.innerText = "Locate the recorded page label in the document; this preview cannot jump to that label.";
      entry.appendChild(hint);
    }
  } else {
    const hint = document.createElement("p");
    hint.innerText = source.file ? "Preview is available for PDF and text documents only." : "Document name not recorded; a preview link is unavailable.";
    entry.appendChild(hint);
  }
  return entry;
}

function previewLink(file, page, label = "Preview", inspect = true) {
  const link = document.createElement("a");
  const pageNumber = Number(page);
  const fragment =
    /\.pdf$/i.test(file) && Number.isInteger(pageNumber) && pageNumber > 0
      ? `#page=${pageNumber}`
      : "";
  link.href = `http://127.0.0.1:8000/documents/${encodeURIComponent(file)}/preview${fragment}`;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.innerText = label;
  if (inspect) link.addEventListener("click", (event) => {
    if (event?.ctrlKey || event?.metaKey || event?.shiftKey || (event?.button && event.button !== 0)) return;
    event?.preventDefault();
    openInspector(file, page, link);
  });
  return link;
}

let inspectorTrigger = null;
let chatControls = [];
let chatMenus = [];

function closeChatMenus(except = null) {
  for (const menu of chatMenus) if (menu !== except) menu.open = false;
}

function setWorkspaceView(view) {
  const app = document.getElementById("app");
  app.dataset.view = view;
  document.getElementById("conversationPanel").hidden = view !== "chat";
  document.getElementById("libraryPanel").hidden = view !== "library";
  document.getElementById("exploreNav").setAttribute("aria-current", view === "chat" ? "page" : "false");
  document.getElementById("libraryNav").setAttribute("aria-current", view === "library" ? "page" : "false");
  app.dataset.sidebar = "closed";
  document.getElementById("menuButton").setAttribute("aria-expanded", "false");
  closeChatMenus();
  syncOverlayState();
  document.getElementById(view === "library" ? "libraryHeading" : "conversationTitle").focus();
}

function syncOverlayState() {
  const app = document.getElementById("app");
  const width = typeof window === "undefined" ? 1440 : window.innerWidth || 1440;
  const inspectorOverlay = app.dataset.inspector === "open" && width <= 1200;
  const sidebarOverlay = app.dataset.sidebar === "open" && width <= 800;
  for (const id of ["workspaceHeader", "conversationPanel", "libraryPanel"])
    document.getElementById(id).inert = inspectorOverlay || sidebarOverlay;
  document.getElementById("chatSidebar").inert = inspectorOverlay;
  const inspector = document.getElementById("documentInspector");
  inspector.setAttribute("role", inspectorOverlay ? "dialog" : "complementary");
  if (inspectorOverlay) inspector.setAttribute("aria-modal", "true");
  else inspector.removeAttribute("aria-modal");
}

function openInspector(file, page, trigger) {
  const app = document.getElementById("app");
  inspectorTrigger = trigger || null;
  app.dataset.inspector = "open";
  app.dataset.sidebar = "closed";
  document.getElementById("menuButton").setAttribute("aria-expanded", "false");
  document.getElementById("documentInspector").hidden = false;
  document.getElementById("inspectorTitle").innerText = file || "Unknown document";
  const label = recordedPage(page);
  document.getElementById("inspectorPage").innerText = label === null ? "Page not recorded" : `Recorded page: ${label}`;
  const actions = document.getElementById("inspectorActions");
  actions.innerHTML = "";
  const frame = document.getElementById("sourceFrame");
  frame.hidden = !canPreview(file);
  frame.src = "about:blank";
  if (canPreview(file)) {
    const original = previewLink(file, page, "Open original ↗", false);
    actions.appendChild(original);
    frame.src = original.href;
    frame.title = `Preview of ${file}${label === null ? "" : `, page ${label}`}`;
    document.getElementById("inspectorStatus").innerText = "Original document. If the preview is unavailable in your browser, choose Open original.";
  } else document.getElementById("inspectorStatus").innerText = "No supported preview is available for this source. Only PDF and text previews are supported.";
  closeChatMenus();
  syncOverlayState();
  document.getElementById("closeInspector").focus();
}

function closeInspector() {
  document.getElementById("app").dataset.inspector = "closed";
  document.getElementById("documentInspector").hidden = true;
  document.getElementById("sourceFrame").src = "about:blank";
  syncOverlayState();
  if (inspectorTrigger && inspectorTrigger.isConnected !== false) inspectorTrigger.focus();
  else document.getElementById(document.getElementById("app").dataset.view === "library" ? "refreshDocuments" : "question").focus();
  inspectorTrigger = null;
}

document.getElementById("closeInspector").addEventListener("click", closeInspector);
document.getElementById("libraryNav").addEventListener("click", () => setWorkspaceView("library"));
document.getElementById("exploreNav").addEventListener("click", () => setWorkspaceView("chat"));

let currentChatId = null;
let chatCache = [];
let chatListVersion = 0;
let chatListError = false;
let conversationConfirmation = null;
let conversationRename = null;

function focusConversationActions(chatId) {
  const menu = chatMenus.find(item => item.dataset.chatId === String(chatId));
  if (menu) menu.children[0].focus();
  else document.getElementById("chatSearch").focus();
}

function finishConversationRename(title) {
  const pending = conversationRename;
  if (!pending) return;
  conversationRename = null;
  const dialog = document.getElementById("renameConversationDialog");
  document.getElementById("saveConversationRename").disabled = true;
  if (dialog.open) dialog.close();
  if (pending.trigger && pending.trigger.isConnected !== false) pending.trigger.focus();
  else focusConversationActions(pending.chatId);
  pending.resolve(title);
}

function requestConversationRename(chat, trigger) {
  if (conversationRename || conversationConfirmation) return Promise.resolve(null);
  const dialog = document.getElementById("renameConversationDialog");
  if (typeof dialog.showModal !== "function") {
    feedback("chatListStatus", "error", "This browser cannot open the rename dialog. Use a current browser; the title was not changed.");
    return Promise.resolve(null);
  }
  const input = document.getElementById("renameConversationTitle");
  input.value = chat.title;
  input.removeAttribute("aria-invalid");
  document.getElementById("renameConversationError").innerText = "";
  document.getElementById("saveConversationRename").disabled = false;
  return new Promise(resolve => {
    conversationRename = { resolve, trigger: trigger || document.activeElement, chatId: chat.id };
    try {
      dialog.showModal();
      input.focus();
      input.select();
    } catch (_) {
      finishConversationRename(null);
      feedback("chatListStatus", "error", "Could not open the rename dialog. The title was not changed.");
    }
  });
}

document.getElementById("renameConversationForm").addEventListener("submit", event => {
  event.preventDefault();
  if (!conversationRename) return;
  const input = document.getElementById("renameConversationTitle");
  const title = input.value.trim();
  if (!title) {
    input.setAttribute("aria-invalid", "true");
    document.getElementById("renameConversationError").innerText = "Enter a conversation title.";
    input.focus();
    input.select();
    return;
  }
  finishConversationRename(title);
});
document.getElementById("cancelConversationRename").addEventListener("click", () => finishConversationRename(null));
document.getElementById("renameConversationDialog").addEventListener("cancel", event => {
  event.preventDefault();
  finishConversationRename(null);
});
document.getElementById("renameConversationDialog").addEventListener("close", () => {
  if (!document.getElementById("renameConversationDialog").open) finishConversationRename(null);
});

function finishConversationConfirmation(confirmed) {
  const pending = conversationConfirmation;
  if (!pending) return;
  conversationConfirmation = null;
  const dialog = document.getElementById("deleteConversationDialog");
  document.getElementById("confirmConversationDelete").disabled = true;
  if (dialog.open) dialog.close();
  if (pending.trigger && pending.trigger.isConnected !== false) pending.trigger.focus();
  else document.getElementById("newChatButton").focus();
  pending.resolve(confirmed);
}

function requestConversationDeletion(chat, trigger) {
  if (conversationConfirmation) return Promise.resolve(false);
  const dialog = document.getElementById("deleteConversationDialog");
  if (typeof dialog.showModal !== "function") {
    feedback("chatListStatus", "error", "This browser cannot open the confirmation dialog. Use a current browser; nothing was deleted.");
    return Promise.resolve(false);
  }
  document.getElementById("deleteConversationName").innerText = chat.title;
  document.getElementById("confirmConversationDelete").disabled = false;
  return new Promise(resolve => {
    conversationConfirmation = { resolve, trigger: trigger || document.activeElement };
    try {
      dialog.showModal();
      document.getElementById("cancelConversationDelete").focus();
    } catch (_) {
      finishConversationConfirmation(false);
      feedback("chatListStatus", "error", "Could not open the confirmation dialog. Nothing was deleted.");
    }
  });
}

document.getElementById("cancelConversationDelete").addEventListener("click", () => finishConversationConfirmation(false));
document.getElementById("confirmConversationDelete").addEventListener("click", () => finishConversationConfirmation(true));
document.getElementById("deleteConversationDialog").addEventListener("cancel", event => {
  event.preventDefault();
  finishConversationConfirmation(false);
});
document.getElementById("deleteConversationDialog").addEventListener("close", () => {
  if (!document.getElementById("deleteConversationDialog").open) finishConversationConfirmation(false);
});
let busy = false;
let activeResponse = null;
document.getElementById("stopButton").addEventListener("click", () => {
  if (!activeResponse || activeResponse.cancelled || activeResponse.completed) return;
  activeResponse.cancelled = true;
  activeResponse.controller.abort();
  document.getElementById("stopButton").disabled = true;
  feedback("answer", "notice", "Stopping… Text already received will stay visible.");
});
function renderSearchScope() {
  const select = document.getElementById("course");
  select.title = select.value ? `Search only ${select.value}` : "Search all uploaded courses";
}
function setBusy(value) {
  busy = value;
  document.getElementById("stopButton").hidden = !value || !activeResponse;
  document.getElementById("stopButton").disabled = !value || !activeResponse || activeResponse.cancelled || activeResponse.completed;
  if (!value && document.getElementById("answer").className === "feedback working")
    document.getElementById("answer").className = "feedback notice";
  for (const id of ["askButton", "newChatButton", "course"]) {
    document.getElementById(id).disabled = value;
  }
  for (const control of chatControls) control.disabled = value;
  if (value) closeChatMenus();
  renderSearchScope();
}
function renderHistory() {
  document.getElementById("chat").innerHTML = "";
  for (const message of conversationHistory) {
    addMessage(message.role === "user" ? "You" : "Assistant", message.content);
  }
}
document.getElementById("newChatButton").addEventListener("click", () => {
  if (busy) return;
  currentChatId = null;
  conversationHistory.length = 0;
  renderHistory();
  document.getElementById("answer").innerText = "";
  document.getElementById("sources").innerHTML = "";
  document.getElementById("question").value = "";
  renderChatList();
  setWorkspaceView("chat");
});

// Completed exchanges used for conversational follow-ups.
const conversationHistory = [];
const button = document.getElementById("askButton");
button.addEventListener("click", async () => {
  if (busy) return;
  const question = document.getElementById("question").value.trim();
  const course = document.getElementById("course").value;

  // Validate the question before sending it to the API
  if (!question.trim()) {
    document.getElementById("answer").innerText = "Please enter a question.";
    return;
  }

  const historyForRequest = [...conversationHistory];

  addMessage("You", question);
  document.getElementById("question").value = "";
  const requestState = { controller: new AbortController(), cancelled: false, completed: false };
  activeResponse = requestState;
  setBusy(true);

  feedback("answer", "working", "Getting your question ready…");
  document.getElementById("sources").innerHTML = "";

  try {
    if (currentChatId === null) {
      await createChat(question, course, requestState.controller.signal);
      // A list refresh failure must not abort a successfully created chat.
      void loadChats().catch(() => {});
    }
    requestState.controller.signal.throwIfAborted();
    const response = await fetch("http://127.0.0.1:8000/ask/stream", {
      method: "POST",
      signal: requestState.controller.signal,
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        question,
        course: course || null,
        history: historyForRequest,
        chat_id: currentChatId,
      }),
    });

    if (!response.ok) {
      throw new Error("API request failed");
    }
    let data;
    let assistantMessage = null;
    let streamedAnswer = "";
    await readAnswerStream(response, (event) => {
      if (event.type === "status") {
        feedback("answer", "working", event.message);
      } else if (event.type === "delta") {
        if (!assistantMessage) assistantMessage = addMessage("Assistant", "");
        streamedAnswer += event.text;
        assistantMessage.innerText = streamedAnswer;
        feedback("answer", "working", "Writing your answer… You can read it as it arrives.");
      } else if (event.type === "done") {
        data = event;
        requestState.completed = true;
        document.getElementById("stopButton").disabled = true;
      }
    }, requestState.controller.signal);
    if (!assistantMessage) assistantMessage = addMessage("Assistant", data.answer);
    assistantMessage.innerText = data.answer;

    // Display the answer and sources from the API response
    conversationHistory.push(
      { role: "user", content: question },
      { role: "assistant", content: data.answer },
    );
    document.getElementById("answer").innerText = "";
    const selectedCourse = course || "All courses";
    const seenSources = new Set();
    const sources = data.sources.filter((source) => {
      const key = JSON.stringify([source.file || null, recordedPage(source.page)]);
      if (seenSources.has(key)) return false;
      seenSources.add(key);
      return true;
    });
    if (sources.length > 0) {
      const details = document.createElement("details");
      details.className = "answer-sources";
      const summary = document.createElement("summary");
      summary.innerText = `Show sources (${sources.length})`;
      details.appendChild(summary);
      const scope = document.createElement("p");
      scope.innerText = `Search scope: ${selectedCourse}`;
      details.appendChild(scope);
      for (const source of sources) {
        details.appendChild(sourceEntry(source));
      }
      document.getElementById("chat").appendChild(details);
    }
  } catch (error) {
    if (requestState.cancelled) {
      feedback("answer", "notice", "Stopped. Any text received is kept in this view; only completed answers are saved.");
      return;
    }
    // Restore the submitted question only if the user has not started another draft.
    const input = document.getElementById("question");
    if (!input.value) input.value = question;
    renderHistory();
    // Reload SQLite after an uncertain network failure before allowing a retry.
    if (currentChatId !== null) {
      try {
        const response = await fetch(`http://127.0.0.1:8000/chats/${currentChatId}/messages`);
        if (!response.ok) throw new Error("Reload failed");
        const data = await response.json();
        conversationHistory.splice(
          0,
          conversationHistory.length,
          ...data.messages.map(({ role, content }) => ({ role, content })),
        );
        renderHistory();
      } catch (_) {}
    }
    feedback(
      "answer",
      "error",
      error.fromAnswerStream ? error.message : "Could not complete the request. Check that the backend and Ollama are running, and inspect the saved chat before retrying.",
    );
  } finally {
    if (activeResponse === requestState) activeResponse = null;
    setBusy(false);
  }
});

// Handle upload course selection and new course input visibility
const uploadCourse = document.getElementById("uploadCourse");
const newCourseInput = document.getElementById("newCourse");

uploadCourse.addEventListener("change", () => {
  newCourseInput.hidden = uploadCourse.value !== "__new__";
});

// Handle note upload
const uploadButton = document.getElementById("uploadButton");
let uploading = false;
if (typeof window !== "undefined")
  window.addEventListener("beforeunload", (event) => {
    if (uploading) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
let pendingPreview = null;
function resetUploadPreview() {
  pendingPreview = null;
  document.getElementById("extractionPreview").hidden = true;
  document.getElementById("uploadButton").innerText = "Check file";
}
document.getElementById("noteFile").addEventListener("change", () => {
  resetUploadPreview();
  document.getElementById("uploadStatus").innerText = "";
  const file = document.getElementById("noteFile").files[0];
  document.getElementById("selectedFileName").innerText = file ? file.name : "No file selected";
  const bytes = file?.size;
  document.getElementById("selectedFileSize").innerText = !file
    ? "Choose a document from your device."
    : typeof bytes !== "number" || !Number.isFinite(bytes) || bytes < 0
      ? "Size unavailable"
      : bytes < 1024 ? `${bytes} bytes`
        : bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)} KB`
          : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  const error = file && uploadFileError(file);
  if (error) feedback("uploadStatus", "notice", error);
});

function uploadFileError(file) {
  if (!/\.(pdf|txt)$/i.test(file.name)) return "Only PDF and .txt files are supported.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > 20 * 1024 * 1024) return "This file exceeds the 20 MB upload limit.";
  return null;
}
function showUploadPreview(data) {
  const panel = document.getElementById("extractionPreview");
  panel.hidden = false;
  document.getElementById("extractionSummary").innerText = data.total_pages
    ? `Readable text on ${data.text_pages} of ${data.total_pages} pages · ${data.characters.toLocaleString()} characters`
    : `${data.characters.toLocaleString()} text characters extracted`;
  const warnings = document.getElementById("extractionWarnings");
  warnings.innerHTML = "";
  for (const warning of data.warnings) {
    const item = document.createElement("p");
    item.innerText = warning;
    warnings.appendChild(item);
  }
  document.getElementById("extractionText").innerText = data.preview;
  document.getElementById("previewCaption").innerText = data.preview_truncated
    ? "First 1,500 characters only. This is a sample, not a review of every page."
    : "Extracted text sample. Check that the words and reading order make sense.";
}
function uploadFile(formData, status, endpoint = "/upload") {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `http://127.0.0.1:8000${endpoint}`);
    request.upload.onprogress = (event) => {
      status.className = "feedback working";
      status.innerText = event.lengthComputable
        ? `Sending ${endpoint.endsWith("/preview") ? "file" : "request"}: ${Math.round((event.loaded / event.total) * 100)}%. Processing follows; keep this page open.`
        : "Sending file. Processing follows; keep this page open.";
    };
    request.upload.onload = () => {
      status.className = "feedback working";
      status.innerText =
        "File sent. Reading notes and preparing search data… Please keep this page open.";
    };
    request.onload = () => {
      if (request.status < 200 || request.status >= 300) {
        let message = "The server could not process this file.";
        try {
          const data = JSON.parse(request.responseText);
          if (typeof data.detail === "string") message = data.detail;
        } catch (_) {}
        const error = new Error(message);
        error.rejectedByServer = request.status >= 400 && request.status < 500;
        reject(error);
        return;
      }
      try {
        resolve(JSON.parse(request.responseText));
      } catch (error) {
        reject(error);
      }
    };
    request.onerror = () => reject(new Error("Connection lost"));
    request.onabort = () => reject(new Error("Upload interrupted"));
    request.send(formData);
  });
}
uploadButton.addEventListener("click", async () => {
  if (uploading) return;
  const fileInput = document.getElementById("noteFile");
  let course = uploadCourse.value;

  if (course === "__new__") {
    course = newCourseInput.value.trim();
  }

  const status = document.getElementById("uploadStatus");

  const file = fileInput.files[0];

  if (!file) {
    feedback("uploadStatus", "notice", "Please choose a file.");
    return;
  }

  if (!course) {
    feedback("uploadStatus", "notice", "Please enter a course name.");
    return;
  }

  const fileError = uploadFileError(file);
  if (fileError) {
    feedback("uploadStatus", "notice", fileError);
    return;
  }
  const confirming = pendingPreview !== null;
  const formData = new FormData();
  if (confirming) {
    formData.append("preview_token", pendingPreview.preview_token);
    formData.append("course", course);
  } else formData.append("file", file);

  uploading = true;
  const uploadControls = [uploadButton, fileInput, uploadCourse, newCourseInput];
  uploadControls.forEach((control) => {
    control.disabled = true;
  });
  feedback(
    "uploadStatus",
    "working",
    confirming
      ? "Preparing search data… Keep this page open."
      : "Checking your file and extracting a preview… Nothing is being indexed yet.",
  );

  try {
    const data = await uploadFile(formData, status, confirming ? "/upload" : "/upload/preview");
    if (!confirming) {
      pendingPreview = data;
      showUploadPreview(data);
      uploadButton.innerText = "Add to notes";
      feedback(
        "uploadStatus",
        "notice",
        "Review the text and warnings, then choose Add to notes. Nothing has been indexed yet. Preview expires in 15 minutes.",
      );
      return;
    }
    resetUploadPreview();
    feedback(
      "uploadStatus",
      "success",
      `Ready: ${data.filename} was processed and is available for questions.`,
    );
    const refresh = await Promise.allSettled([loadCourses(), loadDocuments()]);
    if (refresh.some((result) => result.status === "rejected"))
      status.innerText +=
        " Saved successfully, but the lists could not refresh. Refresh them before uploading again.";
  } catch (error) {
    resetUploadPreview();
    feedback(
      "uploadStatus",
      "error",
      error.rejectedByServer
        ? error.message
        : confirming
          ? "Could not confirm processing finished. Check that Ollama is running, then check the document list and backend before retrying; the server may still be processing."
          : "Could not check the file. Check your connection and try again. Nothing has been indexed.",
    );
  } finally {
    uploading = false;
    uploadControls.forEach((control) => {
      control.disabled = false;
    });
  }
});

async function loadCourses() {
  const response = await fetch("http://127.0.0.1:8000/courses");
  if (!response.ok) throw new Error("Could not load courses");
  const data = await response.json();

  const askCourse = document.getElementById("course");
  const selectedCourse = askCourse.value;
  const uploadCourse = document.getElementById("uploadCourse");

  askCourse.innerHTML = '<option value="">All courses</option>';

  uploadCourse.innerHTML = `
    <option value="">Select courses</option>
    <option value="__new__">+ Add new courses</option>`;

  for (const course of data.courses) {
    const askOption = document.createElement("option");
    askOption.value = course;
    askOption.innerText = course;
    askCourse.appendChild(askOption);

    const uploadOption = document.createElement("option");
    uploadOption.value = course;
    uploadOption.innerText = course;
    uploadCourse.appendChild(uploadOption);
  }
  if (Array.from(askCourse.options).some((option) => option.value === selectedCourse))
    askCourse.value = selectedCourse;
  else askCourse.value = "";
  renderSearchScope();
}

const deletingDocuments = new Set();
let documentListVersion = 0;

function documentMetadata(doc) {
  const parts = [];
  if (doc.file_type) parts.push(`Type: ${doc.file_type}`);
  if (typeof doc.file_size === "number" && Number.isFinite(doc.file_size) && doc.file_size >= 0)
    parts.push(doc.file_size < 1024 ? `${doc.file_size} bytes` : `${(doc.file_size / 1024).toFixed(1)} KB`);
  if (Number.isInteger(doc.passage_count) && doc.passage_count > 0)
    parts.push(`${doc.passage_count} indexed passage${doc.passage_count === 1 ? "" : "s"}`);
  if (doc.last_modified_date) parts.push(`Document modified: ${doc.last_modified_date}`);
  return parts.join(" · ") || "Additional metadata not available.";
}

async function loadDocuments() {
  const version = ++documentListVersion;
  const status = document.getElementById("documentsStatus");
  status.className = "list-status working";
  status.innerText = "Loading your documents…";
  try {
    const response = await fetch("http://127.0.0.1:8000/documents");
    if (!response.ok) throw new Error("Could not load documents");
    const data = await response.json();
    if (version !== documentListVersion) return;

    const documentsList = document.getElementById("documentsList");
    documentsList.innerHTML = "";

    for (const doc of data.documents) {
      const item = document.createElement("div");
      item.className = "document-card";

      const label = document.createElement("button");
      label.className = "document-title";
      label.innerText = doc.file;
      label.addEventListener("click", () => openInspector(doc.file, null, label));
      const course = document.createElement("p");
      course.className = "document-course";
      course.innerText = `Course: ${doc.course || "Unassigned"}`;
      const metadata = document.createElement("p");
      metadata.className = "document-metadata";
      metadata.innerText = documentMetadata(doc);

      const deleteButton = document.createElement("button");
      deleteButton.innerText = "Delete";
      deleteButton.setAttribute("aria-label", `Delete ${doc.file}`);
      deleteButton.disabled = deletingDocuments.has(doc.file);
      deleteButton.addEventListener("click", async () => {
        if (deletingDocuments.has(doc.file)) return;
        const confirmed = confirm(`Delete "${doc.file}" from Ash? This removes its uploaded file and indexed passages. Saved chat text will remain, but its source links may stop opening.`);

        if (!confirmed) return;

        deletingDocuments.add(doc.file);
        deleteButton.disabled = true;
        feedback("documentActionStatus", "working", `Deleting ${doc.file}…`);
        try {
          const response = await fetch(
            `http://127.0.0.1:8000/documents/${encodeURIComponent(doc.file)}`,
            { method: "DELETE" },
          );

          if (!response.ok) throw new Error("Deletion failed");
          item.remove();
          if (document.getElementById("app").dataset.inspector === "open" && document.getElementById("inspectorTitle").innerText === doc.file)
            closeInspector();
          const refreshed = await Promise.allSettled([loadDocuments(), loadCourses()]);
          if (refreshed.some(result => result.status === "rejected"))
            feedback("documentActionStatus", "notice", `Deleted ${doc.file}. A list could not refresh; choose Refresh before another document operation.`);
          else feedback("documentActionStatus", "success", `Deleted ${doc.file}.`);
        } catch (_) {
          feedback("documentActionStatus", "error", `Could not confirm deletion of ${doc.file}. Check your connection and choose Refresh before retrying; deletion may have partially completed.`);
        } finally {
          deletingDocuments.delete(doc.file);
          deleteButton.disabled = false;
        }
      });

      item.appendChild(label);
      item.appendChild(course);
      item.appendChild(metadata);
      item.appendChild(deleteButton);

      documentsList.appendChild(item);
    }
    status.className = "list-status";
    document.getElementById("documentCount").innerText = String(data.documents.length);
    status.innerText = data.documents.length
      ? `${data.documents.length} document${data.documents.length === 1 ? "" : "s"} · All courses`
      : "Your Library is empty. Add a PDF or text file using Upload notes to get started.";
  } catch (error) {
    if (version !== documentListVersion) return;
    status.className = "list-status";
    status.innerText = "Could not load your documents. Check the backend, then choose Refresh.";
    throw error;
  }
}

function defaultChatTitle(question) {
  const cleaned = question.replace(/\s+/g, " ").trim()
    .replace(/^(?:please\s+)?(?:can|could|would)\s+you\s+(?:please\s+)?/i, "")
    .replace(/^please\s+/i, "").trim();
  if (!cleaned) return "New conversation";
  const title = cleaned[0].toUpperCase() + cleaned.slice(1);
  const characters = Array.from(title);
  if (characters.length <= 72) return title;
  const shortened = characters.slice(0, 71).join("");
  const boundary = shortened.lastIndexOf(" ");
  return (boundary >= 36 ? shortened.slice(0, boundary) : shortened) + "…";
}

async function createChat(question, course, signal) {
  const title = defaultChatTitle(question);
  const response = await fetch("http://127.0.0.1:8000/chats", {
    method: "POST",
    signal,
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      title: title,
      course: course || null,
    }),
  });

  if (!response.ok) {
    throw new Error("Could not create chat");
  }

  const data = await response.json();

  currentChatId = data.id;
  chatCache = [data, ...chatCache.filter(chat => chat.id !== data.id)];
  renderChatList();

  return data;
}

function renderChatList() {
  const status = document.getElementById("chatListStatus");
  const query = document.getElementById("chatSearch").value.trim().replace(/\s+/g, " ").toLowerCase();
  const matching = chatCache.filter(chat => chat.title.replace(/\s+/g, " ").toLowerCase().includes(query));
  document.getElementById("clearChatSearch").hidden = !query;
  const active = chatCache.find(chat => chat.id === currentChatId);
  document.getElementById("conversationTitle").innerText = currentChatId === null
    ? "Your study desk" : active?.title || "Conversation";
  const chatList = document.getElementById("chatList");
  chatList.innerHTML = "";
  chatControls = [];
  chatMenus = [];

  for (const chat of matching) {
    const row = document.createElement("div");
    row.className = "chat-row";
    const button = document.createElement("button");

    button.innerText = chat.title;
    button.title = chat.title;
    button.className = "chat-open";
    button.setAttribute("aria-current", String(chat.id === currentChatId));

    button.disabled = busy;
    button.addEventListener("click", async () => {
      if (busy) return;
      setBusy(true);
      feedback("answer", "working", "Opening your saved conversation…");
      try {
        const response = await fetch(`http://127.0.0.1:8000/chats/${chat.id}/messages`);
        if (!response.ok) throw new Error("Could not load chat");
        const data = await response.json();
        const loadedMessages = data.messages.map(({ role, content }) => ({ role, content }));
        currentChatId = chat.id;
        conversationHistory.splice(
          0,
          conversationHistory.length,
          ...loadedMessages,
        );
        const courseSelect = document.getElementById("course");
        if (
          chat.course &&
          !Array.from(courseSelect.options).some((option) => option.value === chat.course)
        ) {
          const option = document.createElement("option");
          option.value = chat.course;
          option.innerText = chat.course;
          courseSelect.appendChild(option);
        }
        courseSelect.value = chat.course || "";
        renderHistory();
        renderChatList();
        setWorkspaceView("chat");
        document.getElementById("sources").innerHTML = "";
        document.getElementById("answer").innerText = "";
        if (!data.messages.length)
          feedback("answer", "notice", "This conversation has no saved messages yet. Ask a question to continue.");
      } catch (error) {
        document.getElementById("answer").innerText =
          "Could not load chat. Your current conversation is still selected.";
      } finally {
        setBusy(false);
      }
    });

    row.appendChild(button);
    chatControls.push(button);
    const menu = document.createElement("details");
    menu.className = "chat-actions";
    menu.dataset.chatId = String(chat.id);
    const summary = document.createElement("summary");
    summary.innerText = "⋯";
    summary.setAttribute("aria-label", `Actions for ${chat.title}`);
    menu.appendChild(summary);
    const actions = document.createElement("div");
    actions.className = "chat-action-options";
    menu.appendChild(actions);
    menu.addEventListener("toggle", () => { if (menu.open) closeChatMenus(menu); });
    chatMenus.push(menu);
    for (const action of ["Rename", "Delete"]) {
      const control = document.createElement("button");
      control.innerText = action;
      control.title = `${action} chat`;
      control.setAttribute("aria-label", `${action} ${chat.title}`);
      control.disabled = busy;
      control.addEventListener("click", async () => {
        if (busy || conversationConfirmation || conversationRename) return;
        let title;
        if (action === "Rename") {
          title = await requestConversationRename(chat, control);
          if (title === null) return;
        } else {
          menu.open = false;
          if (!(await requestConversationDeletion(chat, summary))) return;
        }
        if (busy) return;
        setBusy(true);
        let deletionSucceeded = false;
        let refreshFailed = false;
        if (action === "Delete") feedback("chatListStatus", "working", "Deleting conversation…");
        ++chatListVersion;
        try {
          const response = await fetch(`http://127.0.0.1:8000/chats/${chat.id}`, {
            method: action === "Rename" ? "PATCH" : "DELETE",
            ...(action === "Rename"
              ? {
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ title }),
                }
              : {}),
          });
          if (!response.ok) throw new Error("Chat update failed");
          ++chatListVersion;
          if (action === "Rename") {
            chat.title = title;
            chatCache = chatCache.map(item => item.id === chat.id ? { ...item, title } : item);
            button.innerText = title;
          } else {
            deletionSucceeded = true;
            chatCache = chatCache.filter(item => item.id !== chat.id);
            // Remove the confirmed deletion even if refreshing the list fails.
            row.remove();
            if (currentChatId === chat.id) {
              currentChatId = null;
              conversationHistory.length = 0;
              renderHistory();
              document.getElementById("question").value = "";
              document.getElementById("sources").innerHTML = "";
            }
          }
          renderChatList();
          document.getElementById("answer").innerText =
            action === "Rename" ? "Chat renamed." : "Chat deleted.";
          try {
            await loadChats();
          } catch (_) {
            refreshFailed = true;
            document.getElementById("answer").innerText +=
              " Could not refresh the chat list. Refresh the page to reload it.";
          }
          feedback("chatListStatus", refreshFailed ? "notice" : "success", document.getElementById("answer").innerText);
        } catch (error) {
          document.getElementById("answer").innerText =
            `Could not ${action.toLowerCase()} the chat. Refresh the chat list before retrying.`;
          feedback("chatListStatus", "error", document.getElementById("answer").innerText);
        } finally {
          setBusy(false);
          if (deletionSucceeded) document.getElementById("newChatButton").focus();
          else if (action === "Rename") focusConversationActions(chat.id);
        }
      });
      actions.appendChild(control);
      chatControls.push(control);
    }
    row.appendChild(menu);
    chatList.appendChild(row);
  }
  status.className = "list-status";
  status.innerText = !chatCache.length
    ? "No saved chats yet. Your first question starts a conversation."
    : !matching.length
      ? "No conversations match this title. Try another search or choose Clear."
      : query ? `${matching.length} matching conversation${matching.length === 1 ? "" : "s"}` : "";
  if (chatListError)
    status.innerText = chatCache.length
      ? "Could not load saved chats. Showing the last loaded list; choose Refresh chats to retry. " + status.innerText
      : "Could not load saved chats. Choose Refresh chats to retry.";
}

async function loadChats() {
  const version = ++chatListVersion;
  const status = document.getElementById("chatListStatus");
  status.className = "list-status working";
  status.innerText = "Loading your chats…";
  try {
    const response = await fetch("http://127.0.0.1:8000/chats");
    if (!response.ok) throw new Error("Could not load chats");
    const data = await response.json();
    if (version !== chatListVersion) return;
    if (!Array.isArray(data.chats) || data.chats.some(chat => !chat || !Number.isInteger(chat.id) || typeof chat.title !== "string"))
      throw new Error("Invalid conversation list");
    chatCache = data.chats;
    chatListError = false;
    renderChatList();
  } catch (error) {
    if (version !== chatListVersion) return;
    chatListError = true;
    renderChatList();
    throw error;
  }
}

document.getElementById("chatSearch").addEventListener("input", renderChatList);
document.getElementById("clearChatSearch").addEventListener("click", () => {
  document.getElementById("chatSearch").value = "";
  renderChatList();
  document.getElementById("chatSearch").focus();
});
document.getElementById("refreshChats").addEventListener("click", () => loadChats().catch(() => {}));
document
  .getElementById("refreshDocuments")
  .addEventListener("click", async () => {
    const results = await Promise.allSettled([loadDocuments(), loadCourses()]);
    if (results.some(result => result.status === "rejected"))
      feedback("documentActionStatus", "error", "Could not refresh documents or courses. Check the backend and try Refresh again.");
    else feedback("documentActionStatus", "success", "Documents and courses refreshed.");
  });

function addMessage(role, text) {
  const chat = document.getElementById("chat");

  const message = document.createElement("div");
  message.className = `message ${role === "You" ? "user" : "assistant"}`;
  message.innerText = text;

  chat.appendChild(message);
  return message;
}

if (typeof window !== "undefined") {
  const app = document.getElementById("app");
  document.getElementById("course").addEventListener("change", renderSearchScope);
  document.addEventListener("click", (event) => {
    for (const menu of chatMenus) if (!menu.contains(event.target)) menu.open = false;
  });
  const menu = document.getElementById("menuButton");
  const closeSidebar = () => {
    app.dataset.sidebar = "closed";
    menu.setAttribute("aria-expanded", "false");
    syncOverlayState();
    menu.focus();
  };
  menu.addEventListener("click", () => {
    const open = app.dataset.sidebar !== "open";
    app.dataset.sidebar = open ? "open" : "closed";
    menu.setAttribute("aria-expanded", String(open));
    syncOverlayState();
    if (open) document.getElementById("closeSidebar").focus();
    else menu.focus();
  });
  document.getElementById("closeSidebar").addEventListener("click", closeSidebar);
  document.addEventListener("keydown", (event) => {
    if (conversationConfirmation || conversationRename) return; // The native modal owns Escape and keyboard focus.
    if (event.key === "Escape") {
      if (app.dataset.inspector === "open") closeInspector();
      else if (chatMenus.some(menu => menu.open)) {
        const opened = chatMenus.find(menu => menu.open);
        closeChatMenus();
        opened.children[0].focus();
      } else { closeSidebar(); menu.focus(); }
    }
  });
  window.addEventListener("resize", syncOverlayState);
  document.getElementById("noteFile").addEventListener("change", () => {
    document.getElementById("uploadOptions").open = true;
  });
  document.getElementById("question").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      document.getElementById("askButton").click();
    }
  });
  document.getElementById("newChatButton").addEventListener("click", () => {
    if (!busy) {
      document.getElementById("question").focus();
    }
  });
  const thread = document.getElementById("thread");
  let follow = true;
  thread.addEventListener("scroll", () => {
    follow = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 120;
  });
  new MutationObserver(() => {
    if (follow) thread.scrollTop = thread.scrollHeight;
  }).observe(document.getElementById("chat"), {
    childList: true,
    subtree: true,
    characterData: true,
  });
}
Promise.allSettled([loadCourses(), loadDocuments(), loadChats()]).then((results) => {
  if (results.some((result) => result.status === "rejected"))
    document.getElementById("answer").innerText =
      "Some data could not load. Check the backend and refresh.";
});
