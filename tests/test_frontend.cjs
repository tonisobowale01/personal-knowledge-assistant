const fs = require("fs");
const vm = require("vm");
const assert = require("assert/strict");
class Element {
  constructor() {
    this.children = [];
    this.value = "";
    this.innerText = "";
    this.disabled = false;
    this.listeners = {};
    this.style = {};
    this.dataset = {};
    this.options = [];
    this.files = [];
  }
  set innerHTML(value) {
    this.children = [];
    this.options = [];
  }
  appendChild(item) {
    this.children.push(item);
    this.options.push(item);
    item.parent = this;
  }
  remove() {
    this.parent.children = this.parent.children.filter((item) => item !== this);
  }
  setAttribute(name, value) {
    (this.attributes ||= {})[name] = value;
  }
  removeAttribute(name) { delete (this.attributes ||= {})[name]; }
  focus() {
    this.focused = true;
    document.activeElement = this;
  }
  select() { this.selectionStart=0; this.selectionEnd=this.value.length; }
  showModal() { this.open = true; this.modalCalls = (this.modalCalls || 0) + 1; }
  close() { this.open = false; this.listeners.close?.(); }
  addEventListener(name, callback) {
    this.listeners[name] = callback;
  }
}
const elements = {};
const document = {
  getElementById: (id) => (elements[id] ||= new Element()),
  createElement: (tag) => Object.assign(new Element(), { tagName: tag.toUpperCase() }),
  createTextNode: (text) => Object.assign(new Element(), { innerText: text }),
};
const uploads = [];
class FakeXHR {
  constructor() {
    this.upload = {};
  }
  open(method, url) {
    this.method = method;
    this.url = url;
  }
  send(body) {
    this.body = body;
    uploads.push(this);
  }
}
class FakeFormData {
  constructor() {
    this.fields = [];
  }
  append(...pair) {
    this.fields.push(pair);
  }
}
let chats = [],
  messages = {},
  nextId = 1,
  failCreate = false,
  failLoad = false,
  failAsk = false;
let holdAsk;
let customAnswerStream = null;
let confirmed = false,
  failMutation = false,
  failList = false;
const requests = [];
const fetchPaths = [];
let documentRows = [
  {file:"Notes with spaces.pdf",course:"OS",file_type:"application/pdf",file_size:2048,passage_count:3,last_modified_date:"2026-10-07"},
  {file:"sample.txt",course:"OS"},
];
let courseRows = ["OS"], failDocuments = false, failCourses = false, failDelete = false, networkDelete = false, holdDelete = null;
let nextDocumentResponse = null;
const documentDeletions = [];
let confirmationText = "";
let holdChatMutation = null;
const chatMutations = [];
let nextChatListResponse = null;
const fetch = async (url, options = {}) => {
  const path = url.replace("http://127.0.0.1:8000", "");
  fetchPaths.push(path);
  const body = options.body ? JSON.parse(options.body) : null;
  if (path === "/courses") return response({ courses: courseRows }, !failCourses);
  if (path.startsWith("/documents/") && options.method === "DELETE") {
    documentDeletions.push(path);
    if(holdDelete) await holdDelete;
    if(networkDelete) throw new Error("Connection lost");
    if(failDelete) return response({},false);
    documentRows=documentRows.filter(doc=>doc.file!==decodeURIComponent(path.slice("/documents/".length)));
    return response({deleted:true});
  }
  if (path === "/documents" && nextDocumentResponse) {
    const pending = nextDocumentResponse;
    nextDocumentResponse = null;
    return pending;
  }
  if (path === "/documents")
    return response({documents:documentRows},!failDocuments);
  if (path === "/chats" && options.method === "POST") {
    if (failCreate) return response({}, false);
    const chat = { id: nextId++, ...body };
    chats.push(chat);
    messages[chat.id] = [];
    return response(chat);
  }
  if (path === "/chats" && nextChatListResponse) {
    const pending = nextChatListResponse;
    nextChatListResponse = null;
    return pending;
  }
  if (path === "/chats") return response({ chats:chats.map(chat=>({...chat})) }, !failList);
  if (path.startsWith("/chats/") && ["PATCH", "DELETE"].includes(options.method)) {
    chatMutations.push({path,method:options.method});
    if (holdChatMutation) await holdChatMutation;
    if (failMutation) return response({}, false);
    const id = Number(path.split("/")[2]);
    if (options.method === "PATCH") chats.find((chat) => chat.id === id).title = body.title;
    else {
      chats = chats.filter((chat) => chat.id !== id);
      delete messages[id];
    }
    return response({});
  }
  if (path.startsWith("/chats/"))
    return response({ messages: messages[path.split("/")[2]] }, !failLoad);
  if (path === "/ask/stream") {
    requests.push(body);
    if (customAnswerStream) return customAnswerStream.response;
    if (holdAsk) await holdAsk;
    if (failAsk)
      return streamResponse([
        { type: "delta", text: "Partial" },
        { type: "error", message: "Ollama is unavailable. Start Ollama and retry." },
      ]);
    messages[body.chat_id].push(
      { role: "user", content: body.question },
      { role: "assistant", content: "Answer" },
    );
    return streamResponse([
      { type: "status", message: "Searching" },
      { type: "delta", text: "An" },
      { type: "delta", text: "swer" },
      {
        type: "done",
        answer: "Answer",
        sources: [
          { file: "Notes with spaces.pdf", page: "7" },
          { file: "Notes with spaces.pdf", page: "7" },
          { file: "sample.txt", page: null },
          { file: "sample.txt", page: null },
        ],
      },
    ]);
  }
  throw new Error(path);
};
function streamResponse(events) {
  const bytes = new TextEncoder().encode(
    events.map((event) => JSON.stringify(event) + "\n").join(""),
  );
  let offset = 0;
  return {
    ok: true,
    body: {
      getReader: () => ({
        read: async () => {
          if (offset >= bytes.length) return { done: true };
          const value = bytes.slice(offset, offset + 7);
          offset += 7;
          return { value, done: false };
        },
        cancel: async () => {},
        releaseLock: () => {},
      }),
    },
  };
}
function response(data, ok = true) {
  return { ok, json: async () => data };
}
const context = vm.createContext({
  document,
  fetch,
  console,
  TextDecoder,
  AbortController,
  XMLHttpRequest: FakeXHR,
  FormData: FakeFormData,
  prompt: () => { throw new Error('Native prompt must not be used'); },
  confirm: (text) => { confirmationText=text; return confirmed; },
  alert: () => {},
});
const html = fs.readFileSync(require("path").join(__dirname, "../frontend/index.html"), "utf8");
assert.match(html, /<body\b[^>]*\bdata-server-no-reload(?:\s|>)/);
assert.match(html, /<script\s+src="app\.js"\s+defer><\/script>/);
assert.match(html, /href="styles\.css"/);
const source = fs.readFileSync(require("path").join(__dirname, "../frontend/app.js"), "utf8");
vm.runInContext(source, context);
const state = () =>
  vm.runInContext("({currentChatId,history:conversationHistory.slice(),busy})", context);
const click = (id) => elements[id].listeners.click();
// Map each conversation's open/rename/delete controls without relying on visual placement.
const chatControl = index => {
  const row=elements.chatList.children[Math.floor(index/3)];
  return index%3===0 ? row.children[0] : row.children[1].children[1].children[index%3-1];
};
const deleteConversationControl = async (index, accept) => {
  const pending = chatControl(index).listeners.click();
  assert.equal(elements.deleteConversationDialog.open,true);
  assert.equal(document.activeElement,elements.cancelConversationDelete);
  await click(accept ? "confirmConversationDelete" : "cancelConversationDelete");
  await pending;
};
const openRename = index => {
  const row=elements.chatList.children[Math.floor(index/3)];
  row.children[1].open=true;
  const task=chatControl(index).listeners.click();
  assert.equal(elements.renameConversationDialog.open,true);
  assert.equal(document.activeElement,elements.renameConversationTitle);
  assert.equal(elements.renameConversationTitle.selectionStart,0);
  assert.equal(elements.renameConversationTitle.selectionEnd,elements.renameConversationTitle.value.length);
  return task;
};
const submitRename = () => elements.renameConversationForm.listeners.submit({preventDefault(){}});
const renameConversationControl = async (index, value) => {
  const task=openRename(index);
  if(value===null) await click('cancelConversationRename');
  else { elements.renameConversationTitle.value=value; submitRename(); }
  await task;
};
(async () => {
  await new Promise(setImmediate);
  assert.equal(fetchPaths.some(path=>path.includes('/preview')),false);
  const documentButton=elements.documentsList.children[0].children[0];
  await documentButton.listeners.click();
  assert.equal(elements.app.dataset.inspector,"open");
  assert.equal(elements.sourceFrame.src,"http://127.0.0.1:8000/documents/Notes%20with%20spaces.pdf/preview");
  assert.equal(elements.inspectorTitle.innerText,"Notes with spaces.pdf");
  assert.equal(elements.inspectorActions.children[0].target,"_blank");
  assert.equal(elements.inspectorActions.children[0].rel,"noopener noreferrer");
  await click("closeInspector");
  assert.equal(elements.sourceFrame.src,"about:blank");
  assert.equal(documentButton.focused,true);
  const badPage = vm.runInContext("previewLink('notes.pdf', 'unknown').href", context);
  assert.equal(badPage.endsWith("/preview"), true);
  document.getElementById("noteFile").files = [{ name: "sample.txt" }];
  assert.match(html,/<label class="file-browse" for="noteFile">Browse files<\/label>/);
  assert.match(html,/id="noteFile"[^>]*accept="\.pdf,\.txt"/);
  assert.match(html,/<dialog id="deleteConversationDialog"[^>]*aria-labelledby="deleteConversationHeading"/);
  elements.noteFile.files=[{name:'lecture notes.PDF',size:2*1024*1024}];
  elements.noteFile.listeners.change();
  assert.equal(elements.selectedFileName.innerText,'lecture notes.PDF');
  assert.equal(elements.selectedFileSize.innerText,'2.0 MB');
  elements.noteFile.files=[{name:'<script>literal.txt',size:512}];
  elements.noteFile.listeners.change();
  assert.equal(elements.selectedFileName.innerText,'<script>literal.txt');
  assert.equal(elements.selectedFileSize.innerText,'512 bytes');
  elements.noteFile.files=[];
  elements.noteFile.listeners.change();
  assert.equal(elements.selectedFileName.innerText,'No file selected');
  assert.match(elements.selectedFileSize.innerText,/Choose a document/);
  elements.noteFile.files=[{name:'unsupported.docx',size:10}];
  elements.noteFile.listeners.change();
  assert.match(elements.uploadStatus.innerText,/Only PDF/);
  elements.noteFile.files=[{name:'huge.pdf',size:21*1024*1024}];
  elements.noteFile.listeners.change();
  assert.match(elements.uploadStatus.innerText,/20 MB/);
  context.testFile={name:'boundary.txt',size:20*1024*1024};
  assert.equal(vm.runInContext('uploadFileError(testFile)',context),null);
  elements.noteFile.files=[{name:'sample.txt'}];
  elements.noteFile.listeners.change();
  assert.equal(elements.selectedFileSize.innerText,'Size unavailable');
  elements.uploadCourse.value='__new__';
  elements.uploadCourse.listeners.change();
  assert.equal(elements.newCourse.hidden,false);
  elements.uploadCourse.value='OS';
  elements.uploadCourse.listeners.change();
  assert.equal(elements.newCourse.hidden,true);
  elements.uploadCourse.value = "OS";
  const uploading = click("uploadButton");
  assert.equal(elements.uploadButton.disabled, true);
  assert.equal(elements.noteFile.disabled, true);
  assert.equal(elements.uploadStatus.className, "feedback working");
  await click("uploadButton");
  assert.equal(uploads.length, 1);
  uploads[0].upload.onprogress({ lengthComputable: true, loaded: 5, total: 10 });
  assert.match(elements.uploadStatus.innerText, /50%/);
  uploads[0].upload.onload();
  assert.match(elements.uploadStatus.innerText, /File sent.*Reading notes/);
  assert.equal(elements.uploadButton.disabled, true);
  uploads[0].status = 200;
  uploads[0].responseText = JSON.stringify({
    filename: "sample.txt",
    preview_token: "test-token",
    total_pages: null,
    characters: 30,
    warnings: ["Check reading order"],
    preview: "<script>plain extracted text</script>",
    preview_truncated: false,
  });
  uploads[0].onload();
  await uploading;
  assert.equal(uploads[0].url, "http://127.0.0.1:8000/upload/preview");
  assert.equal(elements.uploadButton.innerText, "Add to notes");
  assert.equal(elements.extractionPreview.hidden, false);
  assert.equal(elements.extractionText.innerText, "<script>plain extracted text</script>");
  assert.match(elements.uploadStatus.innerText, /Nothing has been indexed/);
  const confirming = click("uploadButton");
  assert.equal(uploads[1].url, "http://127.0.0.1:8000/upload");
  assert.ok(
    uploads[1].body.fields.some(
      ([key, value]) => key === "preview_token" && value === "test-token",
    ),
  );
  assert.equal(
    uploads[1].body.fields.some(([key]) => key === "file"),
    false,
  );
  uploads[1].status = 200;
  uploads[1].responseText = JSON.stringify({ filename: "sample.txt", chunks_stored: 3 });
  uploads[1].onload();
  await confirming;
  assert.equal(elements.uploadStatus.className, "feedback success");
  assert.match(elements.uploadStatus.innerText, /Ready: sample.txt/);
  assert.equal(elements.extractionPreview.hidden, true);
  assert.equal(elements.uploadButton.disabled, false);
  elements.uploadCourse.value = "OS";
  const failedUpload = click("uploadButton");
  uploads[2].status = 400;
  uploads[2].responseText = JSON.stringify({ detail: "No readable text was found." });
  uploads[2].onload();
  await failedUpload;
  assert.equal(elements.uploadStatus.className, "feedback error");
  assert.match(elements.uploadStatus.innerText, /No readable text/);
  assert.equal(elements.noteFile.disabled, false);
  elements.noteFile.files = [{ name: "unsupported.docx", size: 10 }];
  await click("uploadButton");
  assert.equal(uploads.length, 3);
  assert.match(elements.uploadStatus.innerText, /Only PDF/);
  elements.noteFile.files = [{ name: "empty.txt", size: 0 }];
  await click("uploadButton");
  assert.equal(uploads.length, 3);
  elements.noteFile.files = [{ name: "huge.pdf", size: 21 * 1024 * 1024 }];
  await click("uploadButton");
  assert.equal(uploads.length, 3);
  elements.noteFile.files = [{ name: "sample.txt", size: 20 }];
  const previewAgain = click("uploadButton");
  uploads[3].status = 200;
  uploads[3].responseText = uploads[0].responseText;
  uploads[3].onload();
  await previewAgain;
  const lostConfirmation = click("uploadButton");
  uploads[4].onerror();
  await lostConfirmation;
  assert.match(elements.uploadStatus.innerText, /may still be processing/);
  assert.equal(elements.extractionPreview.hidden, true);
  elements.uploadCourse.value = "OS";
  failList = false;
  context.window = {};
  elements.course.value="OS";
  vm.runInContext("renderSearchScope()",context);
  assert.equal(elements.course.title,"Search only OS");
  document.getElementById("question").value = "First";
  let release;
  holdAsk = new Promise((resolve) => (release = resolve));
  const pending = click("askButton");
  assert.equal(elements.question.value, "");
  await new Promise(setImmediate);
  assert.equal(state().busy, true);
  assert.equal(elements.answer.className, "feedback working");
  assert.equal(elements.course.disabled,true);
  assert.equal(elements.course.value,"OS");
  await click("askButton");
  await click("newChatButton");
  assert.equal(state().currentChatId, 1);
  elements.question.value = "Next question draft";
  release();
  await pending;
  assert.equal(elements.question.value, "Next question draft");
  holdAsk = null;
  assert.equal(chats.length, 1);
  assert.equal(requests.length, 1);
  assert.equal(requests[0].course, "OS");
  assert.equal(elements.chatList.children.length, 1);
  assert.equal(state().history.length, 2);
  assert.equal(elements.answer.innerText, "");
  const sourceDetails = elements.chat.children.find((e) => e.tagName === "DETAILS");
  assert.equal(sourceDetails.open === true, false);
  assert.equal(sourceDetails.children[0].innerText, "Show sources (2)");
  assert.equal(
    sourceDetails.children[2].children[2].href,
    "http://127.0.0.1:8000/documents/Notes%20with%20spaces.pdf/preview#page=7",
  );
  assert.equal(sourceDetails.children[3].children[0].innerText, "sample.txt");
  assert.equal(sourceDetails.children[2].children[0].innerText, "Notes with spaces.pdf - page 7");
  assert.equal(sourceDetails.children[3].children[1].innerText,"Page not recorded.");
  const citation=sourceDetails.children[2].children[0];
  citation.listeners.click();
  assert.equal(elements.sourceFrame.src,"http://127.0.0.1:8000/documents/Notes%20with%20spaces.pdf/preview#page=7");
  assert.equal(elements.inspectorPage.innerText,"Recorded page: 7");
  await click("closeInspector");
  assert.equal(citation.focused,true);
  assert.equal(elements.sources.children.length, 0);
  assert.equal(
    elements.chat.children.some((e) => e.innerText.startsWith("Sources:")),
    false,
  );
  assert.equal(
    elements.chat.children.some((e) => e.innerText.includes("page null")),
    false,
  );
  elements.question.value = "Follow-up";
  await click("askButton");
  assert.equal(elements.question.value, "");
  assert.equal(requests[1].chat_id, 1);
  assert.equal(requests[1].history.length, 2);
  await click("newChatButton");
  assert.equal(state().currentChatId, null);
  assert.equal(state().history.length, 0);
  elements.question.value = "Second";
  await click("askButton");
  assert.equal(chats.length, 2);
  await chatControl(0).listeners.click();
  assert.equal(state().currentChatId, 1);
  assert.equal(state().history.length, 4);
  assert.equal(elements.course.value, "OS");
  failLoad = true;
  await chatControl(3).listeners.click();
  assert.equal(state().currentChatId, 1);
  assert.equal(state().history.length, 4);
  failLoad = false;
  failAsk = true;
  elements.question.value = "Failed";
  await click("askButton");
  assert.equal(elements.question.value, "Failed");
  assert.match(elements.answer.innerText,/Ollama is unavailable.*Start Ollama/);
  holdAsk = new Promise((resolve) => (release = resolve));
  elements.question.value = "Another failed request";
  const failedPending = click("askButton");
  assert.equal(elements.question.value, "");
  elements.question.value = "Keep this draft";
  release();
  await failedPending;
  holdAsk = null;
  assert.equal(elements.question.value, "Keep this draft");
  assert.equal(state().history.length, 4);
  assert.equal(state().busy, false);
  failAsk = false;
  await click("newChatButton");
  failCreate = true;
  elements.question.value = "Create failure";
  await click("askButton");
  assert.equal(elements.question.value, "Create failure");
  assert.equal(state().currentChatId, null);
  assert.equal(state().history.length, 0);
  assert.equal(state().busy, false);
  failCreate = false;
  await chatControl(0).listeners.click();
  const renameTrigger=chatControl(1);
  const changesBeforeRename=chatMutations.length;
  const invalidRename=openRename(1);
  assert.equal(elements.renameConversationTitle.value,'First');
  elements.renameConversationTitle.value='   ';
  submitRename();
  assert.equal(elements.renameConversationDialog.open,true);
  assert.match(elements.renameConversationError.innerText,/Enter a conversation title/);
  assert.equal(elements.renameConversationTitle.attributes['aria-invalid'],'true');
  assert.equal(chatMutations.length,changesBeforeRename);
  await click('cancelConversationRename');
  await invalidRename;
  assert.equal(document.activeElement,renameTrigger);
  assert.equal(chats[0].title, "First");
  await renameConversationControl(1,null);
  assert.equal(chats[0].title, "First");
  const escapedRename=openRename(1);
  assert.equal(elements.renameConversationError.innerText,'');
  let renameEscape=false;
  elements.renameConversationDialog.listeners.cancel({preventDefault(){renameEscape=true;}});
  await escapedRename;
  assert.equal(renameEscape,true);
  assert.equal(document.activeElement,renameTrigger);
  const duplicateRename=openRename(1);
  const renameShows=elements.renameConversationDialog.modalCalls;
  await chatControl(1).listeners.click();
  assert.equal(elements.renameConversationDialog.modalCalls,renameShows);
  let releaseRename;
  holdChatMutation=new Promise(resolve=>{releaseRename=resolve;});
  elements.renameConversationTitle.value=' Renamed ';
  submitRename();
  await new Promise(setImmediate);
  const renameRequests=chatMutations.length;
  submitRename();
  await chatControl(1).listeners.click();
  assert.equal(chatMutations.length,renameRequests);
  assert.equal(elements.saveConversationRename.disabled,true);
  releaseRename();
  await duplicateRename;
  holdChatMutation=null;
  assert.equal(chats[0].title, "Renamed");
  assert.equal(document.activeElement,elements.chatList.children[0].children[1].children[0]);
  failMutation=true;
  await renameConversationControl(1,'Do not persist a failed rename');
  assert.equal(chats[0].title,'Renamed');
  assert.match(elements.chatListStatus.innerText,/Could not rename/);
  assert.equal(state().busy,false);
  failMutation=false;
  const recoveredRename=openRename(1);
  assert.equal(elements.renameConversationTitle.value,'Renamed');
  await click('cancelConversationRename');
  await recoveredRename;
  assert.equal(state().currentChatId, 1);
  assert.equal(state().history.length, 4);
  confirmed = false;
  const cancelTrigger=elements.chatList.children[0].children[1].children[0];
  const mutationsBeforeCancel=chatMutations.length;
  await deleteConversationControl(2,false);
  assert.equal(chats.length, 2);
  assert.equal(document.activeElement,cancelTrigger);
  assert.equal(chatMutations.length,mutationsBeforeCancel);
  assert.equal(elements.deleteConversationDialog.open,false);
  await click('cancelConversationDelete');
  await click('confirmConversationDelete');
  assert.equal(chatMutations.length,mutationsBeforeCancel);
  const escaping=chatControl(2).listeners.click();
  assert.equal(elements.deleteConversationName.innerText,'Renamed');
  const shows=elements.deleteConversationDialog.modalCalls;
  await chatControl(2).listeners.click();
  assert.equal(elements.deleteConversationDialog.modalCalls,shows);
  let prevented=false;
  elements.deleteConversationDialog.listeners.cancel({preventDefault(){prevented=true;}});
  await escaping;
  assert.equal(prevented,true);
  assert.equal(document.activeElement,cancelTrigger);
  assert.equal(chatMutations.length,mutationsBeforeCancel);
  confirmed = true;
  failMutation = true;
  await deleteConversationControl(2,true);
  assert.equal(chats.length, 2);
  assert.equal(state().currentChatId, 1);
  assert.equal(state().busy, false);
  assert.match(elements.chatListStatus.innerText,/Could not delete/);
  assert.equal(elements.deleteConversationDialog.open,false);
  failMutation = false;
  let releaseChatDeletion;
  holdChatMutation=new Promise(resolve=>{releaseChatDeletion=resolve;});
  const deletingConversation=chatControl(5).listeners.click();
  await click('confirmConversationDelete');
  await new Promise(setImmediate);
  const mutationCount=chatMutations.length;
  await click('confirmConversationDelete');
  await chatControl(5).listeners.click();
  assert.equal(chatMutations.length,mutationCount);
  assert.equal(state().busy,true);
  releaseChatDeletion();
  await deletingConversation;
  holdChatMutation=null;
  assert.equal(chats.length, 1);
  assert.equal(state().currentChatId, 1);
  assert.equal(state().history.length, 4);
  assert.match(elements.chatListStatus.innerText,/Chat deleted/);
  assert.equal(document.activeElement,elements.newChatButton);
  failList = true;
  await deleteConversationControl(2,true);
  assert.equal(chats.length, 0);
  assert.equal(elements.chatList.children.length, 0);
  assert.equal(state().currentChatId, null);
  assert.equal(state().history.length, 0);
  assert.equal(state().busy, false);
  assert.match(elements.chatListStatus.innerText, /Chat deleted.*Could not refresh/);
  failList = false;
  await vm.runInContext("loadChats()", context);
  assert.match(elements.chatListStatus.innerText, /No saved chats yet/);
  const received = [];
  context.testResponse = streamResponse([
    { type: "delta", text: "Hello \u{1F30D}" },
    { type: "done", answer: "Hello \u{1F30D}", sources: [] },
  ]);
  context.collect = (event) => received.push(event);
  await vm.runInContext("readAnswerStream(testResponse, collect)", context);
  assert.equal(received[0].text, "Hello \u{1F30D}");
  context.testResponse = streamResponse([{ type: "delta", text: "Partial" }]);
  await assert.rejects(
    vm.runInContext("readAnswerStream(testResponse, collect)", context),
    /ended unexpectedly/,
  );
  let allowFinish;
  const waiting = new Promise((resolve) => (allowFinish = resolve));
  context.testResponse = {
    body: {
      getReader: () => {
        let index = 0;
        return {
          read: async () => {
            if (index++ === 0)
              return {
                done: false,
                value: new TextEncoder().encode(
                  JSON.stringify({ type: "delta", text: "First words" }) + "\n",
                ),
              };
            if (index === 2) {
              await waiting;
              return {
                done: false,
                value: new TextEncoder().encode(
                  JSON.stringify({ type: "done", answer: "First words", sources: [] }) + "\n",
                ),
              };
            }
            return { done: true };
          },
          cancel: async () => {},
          releaseLock: () => {},
        };
      },
    },
  };
  const before = received.length;
  const reading = vm.runInContext("readAnswerStream(testResponse, collect)", context);
  await new Promise(setImmediate);
  assert.equal(received.length, before + 1);
  assert.equal(received.at(-1).text, "First words");
  allowFinish();
  await reading;
  // Realistic pending reads: cancelling the reader releases a blocked read immediately.
  function controlledStream() {
    let waiting;
    const queue = [];
    let cancelled = 0;
    let released = false;
    return {
      get cancelled() { return cancelled; },
      get released() { return released; },
      push(event) {
        const chunk = {done:false,value:new TextEncoder().encode(JSON.stringify(event)+"\n")};
        if (waiting) { const resolve=waiting; waiting=null; resolve(chunk); }
        else queue.push(chunk);
      },
      response: {ok:true,body:{getReader:()=>({
        read:()=>queue.length ? Promise.resolve(queue.shift()) : new Promise(resolve=>{waiting=resolve;}),
        cancel:async()=>{cancelled++; if(waiting) {waiting({done:true}); waiting=null;}},
        releaseLock:()=>{released=true;},
      })}},
    };
  }
  for (const partial of [false,true]) {
    await click("newChatButton");
    customAnswerStream=controlledStream();
    elements.question.value="Cancel test";
    const pending=click("askButton");
    await new Promise(setImmediate);
    assert.equal(elements.stopButton.hidden,false);
    const beforeRequests=requests.length;
    await click("askButton");
    assert.equal(requests.length,beforeRequests);
    for (const message of ["Searching uploaded notes…","Relevant information prepared.","Generating an answer…"]) {
      customAnswerStream.push({type:"status",message});
      await new Promise(setImmediate);
      assert.equal(elements.answer.innerText,message);
    }
    if(partial) {
      customAnswerStream.push({type:"delta",text:"Keep this partial answer"});
      await new Promise(setImmediate);
    }
    await click("stopButton");
    await click("stopButton");
    await pending;
    assert.equal(state().busy,false);
    assert.equal(elements.stopButton.hidden,true);
    assert.match(elements.answer.innerText,/Stopped/);
    assert.equal(customAnswerStream.cancelled,1);
    assert.equal(customAnswerStream.released,true);
    if(partial) assert.ok(elements.chat.children.some(e=>e.innerText==="Keep this partial answer"));
    assert.equal(state().history.length,0);
    await click("stopButton");
  }
  customAnswerStream=null;
  elements.question.value="Continue after stop";
  await click("askButton");
  assert.equal(state().history.length,2);
  assert.equal(elements.stopButton.hidden,true);
  await click("stopButton");
  // Document metadata, confirmed deletion, duplicate prevention, failures and course scope.
  const findDocument = file => elements.documentsList.children.find(e=>e.children[0].innerText===file);
  const deleteDocumentButton = file => findDocument(file).children.find(e=>e.innerText==="Delete");
  const pdf=findDocument("Notes with spaces.pdf");
  assert.equal(pdf.children[1].innerText,"Course: OS");
  assert.match(pdf.children[2].innerText,/2.0 KB/);
  assert.match(pdf.children[2].innerText,/3 indexed passages/);
  assert.match(pdf.children[2].innerText,/Document modified: 2026-10-07/);
  assert.equal(findDocument("sample.txt").children[2].innerText,"Additional metadata not available.");
  const pdfDelete=deleteDocumentButton("Notes with spaces.pdf");
  confirmed=false;
  await pdfDelete.listeners.click();
  assert.equal(documentDeletions.length,0);
  assert.match(confirmationText,/uploaded file and indexed passages/);
  confirmed=true;
  let releaseDelete;
  holdDelete=new Promise(resolve=>{releaseDelete=resolve;});
  elements.course.value="OS";
  const deleting=pdfDelete.listeners.click();
  assert.equal(pdfDelete.disabled,true);
  assert.match(elements.documentActionStatus.innerText,/Deleting/);
  await pdfDelete.listeners.click();
  assert.equal(documentDeletions.length,1);
  releaseDelete();
  await deleting;
  holdDelete=null;
  assert.equal(documentDeletions[0],"/documents/Notes%20with%20spaces.pdf");
  assert.equal(findDocument("Notes with spaces.pdf"),undefined);
  assert.equal(elements.course.value,"OS");
  assert.match(elements.documentActionStatus.innerText,/Deleted Notes with spaces.pdf/);
  failDelete=true;
  await deleteDocumentButton("sample.txt").listeners.click();
  assert.ok(findDocument("sample.txt"));
  assert.match(elements.documentActionStatus.innerText,/Could not confirm deletion/);
  assert.equal(deleteDocumentButton("sample.txt").disabled,false);
  failDelete=false;
  networkDelete=true;
  await deleteDocumentButton("sample.txt").listeners.click();
  assert.ok(findDocument("sample.txt"));
  networkDelete=false;
  failCourses=true;
  await deleteDocumentButton("sample.txt").listeners.click();
  assert.equal(elements.documentsList.children.length,0);
  assert.match(elements.documentActionStatus.innerText,/Deleted sample.txt.*could not refresh/);
  assert.match(elements.documentsStatus.innerText,/Library is empty/);
  failCourses=false;
  courseRows=[];
  await click("refreshDocuments");
  assert.equal(elements.course.value,"");
  assert.match(elements.documentActionStatus.innerText,/refreshed/);
  failDocuments=true;
  await click("refreshDocuments");
  assert.match(elements.documentsStatus.innerText,/Could not load/);
  assert.match(elements.documentActionStatus.innerText,/Could not refresh/);
  failDocuments=false;
  let releaseOldDocuments;
  nextDocumentResponse=new Promise(resolve=>{releaseOldDocuments=resolve;});
  const oldList=vm.runInContext("loadDocuments()",context);
  documentRows=[{file:"current.txt",course:null}];
  await vm.runInContext("loadDocuments()",context);
  releaseOldDocuments(response({documents:[{file:"stale.txt",course:"OS"}]}));
  await oldList;
  assert.ok(findDocument("current.txt"));
  assert.equal(findDocument("stale.txt"),undefined);
  assert.equal(findDocument("current.txt").children[1].innerText,"Course: Unassigned");
  const longFilename='operating_systems_'.repeat(10)+'.pdf';
  documentRows=[{file:longFilename,course:'Operating Systems'}];
  await vm.runInContext('loadDocuments()',context);
  assert.equal(findDocument(longFilename).children[0].innerText,longFilename);
  documentRows=[];
  await vm.runInContext('loadDocuments()',context);
  assert.equal(elements.documentsList.children.length,0);
  assert.match(elements.documentsStatus.innerText,/Library is empty/);
  for(const [file,page,expected,fragment] of [
    ["lecture.pdf","iv","Recorded page: iv",false],
    ["lecture.pdf","7","Recorded page: 7",true],
    ["lecture.pdf","unknown","Page not recorded.",false],
    ["notes.txt",null,"Page not recorded.",false],
    [null,null,"Page not recorded.",false],
    ["slides.pptx","3","Recorded page: 3",false],
  ]) {
    context.citation={file,page};
    const entry=vm.runInContext("sourceEntry(citation)",context);
    assert.equal(entry.children[1].innerText,expected);
    const link=entry.children.find(e=>e.tagName==="A");
    if(file && /\.(pdf|txt)$/.test(file)) assert.equal(link.href.includes("#page="),fragment);
    else assert.equal(link,undefined);
  }
  // Titles are deterministic at creation only; manual titles survive follow-up questions.
  context.titleQuestion="  Can you please explain FCFS\n scheduling? ";
  assert.equal(vm.runInContext("defaultChatTitle(titleQuestion)",context),"Explain FCFS scheduling?");
  context.titleQuestion="Please compare deadlock and starvation.";
  assert.equal(vm.runInContext("defaultChatTitle(titleQuestion)",context),"Compare deadlock and starvation.");
  context.titleQuestion="  \n ";
  assert.equal(vm.runInContext("defaultChatTitle(titleQuestion)",context),"New conversation");
  context.titleQuestion="Explain "+"operating systems scheduling ".repeat(12);
  const shortened=vm.runInContext("defaultChatTitle(titleQuestion)",context);
  assert.ok(Array.from(shortened).length<=72);
  assert.ok(shortened.endsWith("…"));
  await click("newChatButton");
  elements.question.value="Can you please explain FCFS scheduling?";
  await click("askButton");
  const titleChatId=state().currentChatId;
  assert.equal(chats.find(chat=>chat.id===titleChatId).title,"Explain FCFS scheduling?");
  const rowIndex = id => vm.runInContext(`chatCache.filter(chat=>chat.title.toLowerCase().includes(document.getElementById('chatSearch').value.trim().toLowerCase())).findIndex(chat=>chat.id===${id})`,context)*3;
  let titleIndex=rowIndex(titleChatId);
  assert.equal(chatControl(titleIndex).attributes["aria-current"],"true");
  assert.equal(elements.conversationTitle.innerText,"Explain FCFS scheduling?");
  const actionMenu=elements.chatList.children[Math.floor(titleIndex/3)].children[1];
  assert.equal(actionMenu.tagName,"DETAILS");
  assert.notEqual(actionMenu.open,true);
  assert.match(actionMenu.children[0].attributes['aria-label'],/^Actions for Explain FCFS/);
  actionMenu.open=true;
  actionMenu.listeners.toggle();
  await renameConversationControl(titleIndex+1,"My OS exam plan");
  assert.equal(actionMenu.open,false);
  elements.question.value="And what about deadlocks?";
  const conversationCount=chats.length;
  await click("askButton");
  assert.equal(chats.length,conversationCount);
  assert.equal(chats.find(chat=>chat.id===titleChatId).title,"My OS exam plan");
  assert.equal(elements.conversationTitle.innerText,"My OS exam plan");
  const historyBeforeSearch=JSON.stringify(state().history);
  const requestsBeforeSearch=fetchPaths.length;
  elements.chatSearch.value="OS EXAM";
  elements.chatSearch.listeners.input();
  assert.equal(fetchPaths.length,requestsBeforeSearch);
  assert.equal(elements.chatList.children.length,1);
  assert.equal(chatControl(0).innerText,"My OS exam plan");
  assert.equal(JSON.stringify(state().history),historyBeforeSearch);
  elements.chatSearch.value="nothing matches this";
  elements.chatSearch.listeners.input();
  assert.equal(elements.chatList.children.length,0);
  assert.match(elements.chatListStatus.innerText,/No conversations match/);
  assert.equal(state().currentChatId,titleChatId);
  assert.equal(elements.conversationTitle.innerText,"My OS exam plan");
  await click("clearChatSearch");
  assert.equal(elements.chatSearch.value,"");
  assert.equal(elements.chatSearch.focused,true);
  assert.equal(fetchPaths.length,requestsBeforeSearch);
  failList=true;
  await click("refreshChats");
  assert.ok(elements.chatList.children.some(e=>e.children[0].innerText==="My OS exam plan"));
  assert.match(elements.chatListStatus.innerText,/last loaded list/);
  failList=false;
  let releaseOldChats;
  nextChatListResponse=new Promise(resolve=>{releaseOldChats=resolve;});
  const oldChats=vm.runInContext("loadChats()",context);
  await click("refreshChats");
  releaseOldChats(response({chats:[{id:999,title:"Stale title",course:null}]}));
  await oldChats;
  assert.equal(elements.chatList.children.some(e=>e.children[0].innerText==="Stale title"),false);
  assert.equal(state().currentChatId,titleChatId);
  const emptyChat={id:nextId++,title:"Empty saved conversation",course:"OS"};
  chats.push(emptyChat);messages[emptyChat.id]=[];
  await click("refreshChats");
  await chatControl(rowIndex(emptyChat.id)).listeners.click();
  assert.equal(elements.stopButton.hidden,true);
  assert.equal(state().history.length,0);
  assert.match(elements.answer.innerText,/no saved messages yet/);
  await chatControl(rowIndex(titleChatId)).listeners.click();
  assert.equal(state().history.length,4);
  assert.equal(chatControl(rowIndex(titleChatId)).attributes["aria-current"],"true");
  assert.equal(chatControl(rowIndex(emptyChat.id)).attributes["aria-current"],"false");
  assert.equal(chats.find(chat=>chat.id===titleChatId).title,"My OS exam plan");
  console.log("Rename dialog passed: prefilled selected title, submit/Enter contract, validation, Cancel/Escape, focus restoration, duplicate guard and API-error recovery; Delete behavior retained.");
  console.log("Confirmation/file picker passed: native-modal contract, Cancel/Escape, focus entry/return, duplicate prevention, failure recovery, filename/size display, restrictions and existing upload confirmation.");
  console.log("Conversation management passed: deterministic titles, manual title preservation, cached search/no matches/clear, active navigation, empty history, stale-list rejection, cached-list recovery.");
  console.log("Document/source UX passed: available metadata, confirmation, duplicate deletion, success/failure recovery, course preservation/fallback, empty states, exact page labels and supported previews.");
  console.log("Progress/cancellation passed: backend stages, before-first-token and mid-answer stop, partial preservation, repeat stop, reader cleanup, duplicate prevention.");
  console.log(
    "Streaming passed: fragmented UTF-8, incremental delivery, missing completion, model errors, history recovery.",
  );
  console.log(
    "Upload passed: sending/processing/completion states, duplicate prevention, disabled controls, connection-failure recovery.",
  );
  console.log(
    "Sources passed: collapsed per-answer details, deduplicated preview links, no repeated source text.",
  );
  console.log(
    "Preview links passed: no eager document fetches, encoded filenames, source page links, separate tab.",
  );
  console.log(
    "Rename/delete flows passed: validation, cancellation, persistence updates, active/inactive deletion, failure recovery.",
  );
  console.log(
    "Frontend flow passed: creation, list refresh, continuation, switching, reset, duplicate clicks, load/create/ask failures.",
  );
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
