# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
While the package is pre-1.0, breaking changes may land between **minor**
versions; a deprecation policy will follow the 1.0 release. A patch release
never carries one. Each breaking change is marked `**BREAKING**` in its section
with the reasoning, so read the section for the version you are moving to.

**The git tag is what defines a version.** Where a section's narrative or date
disagrees with the tree its tag points at, the tag is authoritative and the prose
is the error. Tags carry no `v` prefix.

## [Unreleased]

## [0.6.4] - 2026-12-02

Writing a ticket's urgency.

### Added

- **`RequestUpdate.urgency_id`** writes the ticket's urgency (`URGENCY_ID`).
  Measured 2026-12-02 on one instance (a request and an incident, may not
  generalise): an id of the ticket type's own urgencies is stored, sent alone
  or beside `title`, as an int or a string. An id the urgency table does not
  hold is refused with HTTP 590 and not stored. An id of another type's
  urgencies is not reliably refused: an incident given a request's id
  answered 590 and stored it, and a request given an incident's id answered
  200 and stored it. That partial write most likely explains the 590
  measured 2026-08-17, which kept the field out of the model (open items O-URG
  and O-590-PARTIAL, now closed).

## [0.6.3] - 2026-11-30

Clearing the person on an action.

### Added

- **`reassign_action(..., clear_done_by=True)`** empties the action's person
  (`DONE_BY_ID`), alone or in the same write as a new group, so a step moved
  to another group does not keep the person of the group it left. It cannot be
  combined with `done_by_id`. Measured 2026-11-30 on one instance (two
  tickets, may not generalise): `null` and `""` are refused with HTTP 590 on
  both PUT and PATCH, and an integer is stored as sent with no check that it
  names an employee, so the clear sends `0`. The action then reads
  `DONE_BY_ID` 0, not empty; the ticket's `OWNER_ID` followed to 0 within
  150 s.

## [0.6.2] - 2026-11-23

A success response whose body is not JSON raises a typed server error.

There is no 0.6.1 on PyPI: the 0.6.1 tag points at a commit that still
declared 0.6.0, so that release stopped before the upload. This release
carries the same changes.

### Added

- **`EasyvistaMalformedResponseError`**, a subclass of `EasyvistaServerError`,
  exported from the package: the error raised when a success (2xx) response has a
  body that is not JSON. The message gives the status, the content type and the
  byte count (never the body), `.body` holds the raw bytes, and the decode error is
  chained as `__cause__`.

### Fixed

- A success (2xx) response whose body is not JSON raised a bare
  `json.JSONDecodeError` (or `UnicodeDecodeError`), a `ValueError` that a caller
  could mistake for a refused argument. It now raises
  `EasyvistaMalformedResponseError`. The client's own retry does not resend it: a
  2xx means the request was processed.

## [0.6.0] - 2026-11-16

One more of the ticket's workflow-moving writes, named by the guard.

### Added

- **`requalify_ticket(rfc_number, *, allow_workflow_effect, catalog_id=None,
  catalog_code=None, catalog_guid=None)`**: `PUT requests/{rfc}` with a
  `requalified` body holding exactly one catalog key (zero or several raise
  `ValueError` before any request). The vendor documents a requalification as
  starting a new workflow (`action.md`). The method never re-reads: the caller
  confirms a landing with `get_ticket`, because one instance answered HTTP 590
  on an incident requalification that had landed (measured 2026-11-16, tier 4,
  may not generalise).

### Changed

- **BREAKING:** `requalified` is now a workflow envelope (`UNKNOWN`), matched as a
  top-level body key in any casing on any path. A raw `send` of a `requalified`
  body is refused unless the call allows `WorkflowEffect.UNKNOWN`. Before, the
  nested catalog key passed the guard unseen.

## [0.5.0] - 2026-11-10

Two more of the vendor's ticket requests, and a guard that names one more
column. Neither new method takes a status: the package still has no status
setter.

### Added

- **`suspend_ticket(rfc_number, *, allow_workflow_effect, comment=None,
  done_by_id=None)`** and **`restart_ticket(...)`** (same signature), the
  vendor's suspend and restart requests
  ([suspend](https://docs.easyvista.com/docs/rest-api-suspend-an-incident-request.md),
  [restart](https://docs.easyvista.com/docs/rest-api-reopen-an-incident-request.md)):
  `PUT requests/{rfc_number}` with a `suspended` / `restarted` object. The guard
  already named both bodies `WorkflowEffect.UNKNOWN`, so
  `allow_workflow_effect` is a required keyword and the call is refused before
  any request unless it includes `UNKNOWN`; an allowed request is sent once,
  never retried. `comment` and `done_by_id` are left out of the body when
  `None`. The return value is parsed as `close_ticket`'s is.

### Changed

- **BREAKING:** the workflow guard now names `STATUS_ID_ON_CREATE` on an
  existing action (`update_action`, or `PUT actions/{id}` through `send`), as
  it does `STATUS_ID_ON_TERMINATE`. A write that passed before is refused
  without `allow_workflow_effect=WorkflowEffect.UNKNOWN`. Measured 2026-11-09
  and 2026-11-10 on one instance (tier 4, may not generalise): a write to it
  on an existing action changed where the ticket's status went. Creating an
  action or a task is unchanged: the server overwrites the column on create.

### Fixed

- **The `reassign_action` documentation about `OWNING_GROUP_ID`.** It said the
  ticket's owning group does not follow a reassigned step. Measured 2026-11-04
  to 2026-11-10 on one instance (several tickets, may not generalise): it
  follows after a few seconds to about two minutes (consistent with a
  server-side job; inferred, not observed), and `LAST_UPDATE` moves with it;
  the first reading was taken too soon. The status still does not move, the
  step is not started and no action row is added.

## [0.4.3] - 2026-10-08

A patch release of the content reader: a caller can recognise the images a
memo embeds and decide, link by link, what a read writes. Without the new
argument a read is unchanged, byte for byte; writing is unchanged, and so is
everything outside `easyvista_python_client.content`.

### Added

- **`from_transport(..., rewrite_link=callback)`.** The callback is called with
  a `Link` for each link and image the read meets outside code -- an image
  before the link around it, with that link's `enclosing_href` -- and its
  answer is written: `None` keeps the reader's output, a `str` is written as
  literal text, a `Link` replaces the target (an empty `href` drops a link and
  keeps its content, or writes an image as its text). The callback is held in
  a context variable, so concurrent reads each use their own. What it raises
  reaches the caller unchanged; a `ValueError` is not taken for markdownify's
  and answered with the text fallback.
- **`Link` and `RewriteLink`**, exported from `easyvista_python_client.content`.
- **`EasyvistaContentConverter.document_id_of(src)`** returns the
  `DOCUMENT_ID` of an embedded image's `src`
  (`@@EMBEDDED_IMAGE_PATH@@<DOCUMENT_ID>`, how EasyVista's editor embeds a
  pasted image), and **`document_image(document_id, alt=...)`** the Markdown
  of one, spelled as the reader spells it. A `Link` for such an image carries
  its `document_id`. Measured on one instance on 2026-10-07: an image written
  that way through the API displays, for an attachment pasted in the editor
  and for one uploaded with `add_document`.
- `EasyvistaContentConverter.EMBEDDED_IMAGE_PREFIX`.

## [0.4.2] - 2026-10-07

A patch release of the content writer: a link written into a memo opens in a
new window. Reading is unchanged, and so is everything outside
`easyvista_python_client.content`.

### Changed

- **Every link `to_transport` writes carries `target="_blank"
  rel="noopener noreferrer"`**, as a link written in EasyVista's own editor
  does. Without it, EasyVista's memo view opens the link in place, inside its
  own window, so a link to another application seemed to do nothing (measured
  on a live memo, 2026-10-07: links with and without the attributes, side by
  side). Reading ignores both attributes, so `from_transport(to_transport(m))`
  is unchanged for every link.

## [0.4.1] - 2026-10-02

A patch release of the content reader. A `<u>`, `<mark>` or `<ins>` round a
block no longer reads as broken Markdown, four guards of 0.4.0's fixes gain
the tests they lacked, and `docs/content.rst` corrects what it said about
`start` values, `ValueError`, the CVE-2025-6069 tail and a second round
trip. Writing is unchanged, and so is everything outside
`easyvista_python_client.content`. `glpi_python_client`'s port of this
converter makes the same correction.

### Fixed

- **A block inside `<u>`, `<mark>` or `<ins>` read as broken Markdown**, since
  0.4.0 kept these tags raw (fix 11). Markdown has no inline tag round blocks:
  a table inside one read as pipe text, a list, a heading, a quote or a rule
  as its Markdown source, paragraphs were not a fixed point, and
  `<u><pre>code</pre></u>` left a fence open that showed the rest of the memo
  as code. Round a block the tag is now dropped and the blocks kept, as
  `glpi_python_client`'s reader at `917f030` read them. Inside a table cell
  or a heading, whose blocks are one line, the tag stays, and around inline
  content nothing changes. The Markdown read from such a memo changes once.

### Documentation

- `docs/content.rst`, corrected after a review of the converter:
  - a `start` that is not a decimal number counts from 1 as a browser
    counts one holding no digit; a browser reads `" 3"`, `"+3"` or
    `"3abc"` as 3, which the converter counts from 1;
  - any `ValueError` raised while converting degrades the memo to text, not
    only an unreadable `colspan` or `start` (the module and
    `from_transport` docstrings say so too);
  - the CVE-2025-6069 note says that everything after a memo's last `>`
    reads as text, an unterminated comment and a closing tag cut short
    inside a link included, where a patched CPython drops some of it;
  - a second write-and-read cycle changes nothing more except for two
    shapes, adjacent lists with different bullets and a fence whose info
    string holds a character reference, where 0.4.0's page and its
    changelog said it changes nothing;
  - `<u>`, `<mark>` and `<ins>` round a block, and a known hole for
    `<b>`, `<em>` and `<s>` round blocks.
- The `easyvista-ticket-actions` skill says a `<u>` round a block is
  dropped.

### Notes

- Four guards of the 0.4.0 fixes that no test caught are pinned, each by a
  test that fails without it: a second `<` before a space keeps one escape
  (fix 5), a header cell escapes a `|` in `<kbd>` or `<samp>` and splits a
  line break in inline code (fix 6), a table inside an `<a>` without `href`
  stays a table (fix 7), and an ordered item numbered 10 or more indents its
  content by its bullet's width (fix 12). A count pins that the walk finding
  blocks inside `<u>`, `<mark>` and `<ins>` checks each tag about once.

## [0.4.0] - 2026-10-02

Adds Markdown <-> memo HTML conversion as an optional extra, drops Python
3.10, and **stops a ticket's workflow changing by accident -- which is a
breaking release.** `set_status` is gone (it was the vendor close request under
a name that hid it), `close_ticket` requires an explicit opt-in, and every
write the package can tell may change a ticket's workflow is refused before it
is sent unless the call says so. What it cannot tell is not covered (see
*Notes*).

A `0.4.0` section was first prepared on 2026-09-30 around a different
converter. It was never tagged or uploaded, and this section replaces it;
`### Changed since the 2026-09-30 preparation` says what moved, for anyone who
built against that branch.

**Upgrading.** **Python 3.10 is no longer supported** (see `### Removed`). On
3.10, pip keeps resolving `0.3.0`, the last release that installs there. The
converter is purely additive: the core package imports none of the extra's
dependencies. Every other breaking change is in the workflow guard, and each is
marked `**BREAKING**` in `### Changed` or `### Removed`. Read `### Upgrading`
below.

### Added

- **The workflow guard.** `WorkflowEffect` (`INTERRUPTS`, `ADVANCES`,
  `UNKNOWN`) and `EasyvistaWorkflowEffectRefused`, both exported at the package
  root, and `easyvista_python_client.workflow` (`workflow_triggers`,
  `classify_workflow_effects`), which names what a write may do to a ticket's
  workflow. `EasyvistaWorkflowEffectRefused` is a `ValueError`, **not** an
  `EasyvistaError`: the refused write is never sent, so there is no status code
  and nothing transient, and it carries `effects` and `triggers` (what named
  them). A ticket's status follows its workflow -- "Advancing through the steps
  of a workflow changes the status of a ticket." (tier 1) -- so a write that
  touches workflow state is not a bookkeeping write.
- An `allow_workflow_effect=` keyword, taking one `WorkflowEffect` or an
  iterable of them, on `send`, `update_ticket`, `create_action`, `create_task`,
  `update_action` and `end_action` (default: allows nothing), and **required**
  on `close_ticket`. `RequestSpec.allow_workflow_effect` and
  `RequestSpec.allowing()` carry the same opt-in on a request spec.
- `resources.actions.build_get_action(..., fields=...)` projects the item read,
  as the list builders already did.
- `reassign_action(action_id, *, group_id=None, done_by_id=None)` on both
  clients, with `resources.actions.build_reassign_action`: reassign an action
  (for example, escalate the open workflow step to another group) without
  ending it. It is not refused by the workflow guard. The vendor documents no
  reassignment route (tier 1), so the effect was measured: 2026-10-02, one
  instance, two tickets, so it may not generalise -- the group was stored, the
  step stayed open, the ticket's status did not move and no new action rows
  appeared; the ticket's owning group was read on one of the two tickets and
  did not follow the action's. The person write (`done_by_id`) is unmeasured.
- `easyvista_python_client.content.EasyvistaContentConverter`, behind the new
  optional extra `easyvista-python-client[content]`. It has two static
  methods. `from_transport(value, *, plain_text_is_markdown=False)` reads a
  memo, rich-text HTML or plain text, as Markdown. `to_transport(value)`
  renders Markdown as the HTML a memo is written with.

  **The Markdown is CommonMark with GFM tables.** Writing renders it with
  `cmark-gfm`, with only its `table` extension: a newline is a line break, and
  raw HTML passes through. Reading converts HTML with `markdownify`, then
  re-renders the result with `mdformat`, which keeps only the escapes
  CommonMark needs.

  **Text in a memo is literal, and the Markdown spells it so.** A typed
  `__init__` reads as `\_\_init\_\_`, `\\serveur` as `\\\serveur`, `# titre`
  at a line start as `\# titre`, and `<Entrée>` as `\<Entrée>`. Ordinary prose
  such as `fichier_de_test_v2.xlsx`, `C:\Temp`, `R&D` or `Ticket #4521` comes
  back as typed. The aim is that rendering the Markdown displays what the
  memo displayed, and that reading that back gives the same Markdown; the
  measurements below say how far that held, and `docs/content.rst` lists the
  shapes where it does not.

  What else a reader sees:
  - A memo with no HTML element is read as literal lines, a hard break per
    line. Pass `plain_text_is_markdown=True` for a value that is your own
    Markdown: it then passes through, stripped, unless it starts with `<` and
    holds a real HTML element anywhere. So Markdown opening with an autolink
    and carrying inline HTML further on is read as HTML, and loses the
    autolink.
  - A memo holding one real HTML element is read as HTML throughout, so
    Markdown syntax beside it is kept as literal characters. The obsolete
    elements (`<font>`, `<center>`, ...) count as HTML.
  - Underline, highlight and strike, which CommonMark cannot spell, are kept
    as raw `<u>`, `<mark>`, `<ins>` and `<s>`.
  - A table nested in a table is flattened to its words, every one kept and in
    order, and a table without a header row gains an empty one.
  - Nested lists nest and keep their numbers. `<script>`, `<style>`,
    `<template>` and `<title>` bodies are dropped.

  Measured 2026-10-02 on 367 memos read from one preproduction instance on
  2026-10-01 (tier 4, one instance, may not generalise): no memo changed a
  word, and 367 of 367 readings were fixed points. 65 of them displayed
  differently from the memo, each in a documented way that keeps its words:
  in 62 a table gained an empty header row (61 of them a notification
  template's flattened nested table), and 3 had no HTML element and were
  read as literal lines. Synthetic shapes do lose words: a table row longer
  than the first, a `|` in a cell's code or link, an image title holding a
  `"`, and others that `docs/content.rst` lists.

  It is a port of `glpi_python_client`'s `content/conversion.py` at `917f030`,
  plus 15 fixes listed under `### Notes`. **The two should move together.**

  Why it is here: until now this package could only strip HTML to plain text,
  so a downstream GLPI-to-EasyVista sync wrote its own converter. Measured
  2026-09-30 (tier 4, one instance), a GLPI description holding a pasted URL
  and a titled link reached EasyVista with neither link clickable. EasyVista
  stored exactly the HTML it was sent. That converter had escaped `&lt;` a
  second time, fused the link title into the `href`, cut a URL at its first
  `)`, and would read two lone asterisks as emphasis. This converter handles
  each of those correctly (checked 2026-10-02 on synthetic equivalents): a
  `&lt;` is escaped once, a link title stays a `title`, a URL keeps its
  parentheses, and a lone `*` stays literal.

  Two properties are worth knowing before relying on it:
  - **Deep nesting degrades to text.** The conversion is attempted, and a
    `RecursionError` is answered with the memo's words. From a shallow stack,
    the deepest `<div>` document that still converts with its structure is 245
    levels on CPython 3.11 and 327 on 3.12–3.14 (measured 2026-10-02). A caller
    already within about 25 frames of the recursion limit still gets
    `EasyvistaContentError`, and within the last few frames, a bare
    `RecursionError`.
  - **It is not a sanitiser.** Raw HTML, `javascript:` link targets and
    `<javascript:...>` autolinks in the Markdown all go out live, and reading
    keeps a memo's `javascript:` links. A caller relaying Markdown it did not
    write must neutralise raw HTML and executable schemes. Text a memo
    *displays* as markup, such as `&lt;script&gt;`, reads back escaped, as the
    text it is.

  Importing `easyvista_python_client.content` without the extra, or with any
  one of its six packages missing, raises an `ImportError` naming
  `pip install "easyvista-python-client[content]"`.
- `EasyvistaContentError`, a subclass of `EasyvistaError` exported at the
  package root. It is raised for any converter fault the text fallback does
  not absorb, with the underlying exception as `__cause__`. It lives in the
  core package, so it can be caught whether or not the extra is installed.
- The `dev` and `docs` extras now install the `content` extra's packages, with
  the same bounds, since CI runs the converter's tests and the API reference
  imports it. `testing/test_public_api.py` fails if the copies drift, or if
  its list of the extra's import names stops matching `pyproject.toml`.

### Changed

- **BREAKING** `close_ticket` requires `allow_workflow_effect=`, keyword-only
  with no default: leaving it out is a `TypeError`, and a value that does not
  include `WorkflowEffect.INTERRUPTS` is refused with
  `EasyvistaWorkflowEffectRefused` before any request is made. The vendor
  documents the close request as interrupting the workflow (tier 1, see
  *Removed*), so the call site now says that it means to.
- **BREAKING** `end_action` is guarded. Unless `allow_workflow_effect` includes
  `WorkflowEffect.ADVANCES` it first reads the action (one item read projecting
  `ACTION_ID` and `WORKFLOW_ID`) and refuses, with no end request sent, when
  the action is a workflow step (`WORKFLOW_ID` set), when the record comes back
  without a `WORKFLOW_ID` column (which cannot be told from a step), or when
  the read returns a different `ACTION_ID` than the one asked for. `end_all=True`
  always needs `ADVANCES`. Ending an action you created yourself needs no
  opt-in (see *Notes*). If the read fails, its error propagates and nothing is ended.
  Ending a workflow step moves the workflow on -- vendor-documented only by the
  UI's Finish wizard, and measured on one instance on 2026-09-01 (2 of 2), so
  it may not generalise.
- **BREAKING** `end_action`'s explicit `action_id` must be a positive integer.
  `0`, negatives, blanks, RFC numbers, floats and booleans now raise
  `ValueError` before any request, and a numeric string is sent as an integer
  (`"123"` goes out as `123`). `action_id=None` is still refused unless
  `end_all=True`.
- **BREAKING** `update_ticket`, `update_action`, `create_action`, `create_task`
  and `send` refuse a body or route that may change the workflow unless the call
  passes `allow_workflow_effect=`. Named: the workflow-control bodies `closed`,
  `end_action`, `suspended` and `restarted` as a top-level key in any casing on
  any path; on a `requests/{rfc}` route, the status, catalog and parent-request
  columns and a `DELETE`; on an existing `actions/{id}` route, the end date,
  type, parent, ticket and workflow, stage and step columns (creating an action
  or a task names a narrower set); a write to `actions/<x>` where `<x>` is not an
  integer id, which is the vendor's end-action route `PUT
  actions/{rfc_number}`, whatever the body says; every ticket sub-route that is
  a command rather than a record (`close`, `suspend`, `restart`,
  `workflowstart`, ...) and `requests/without-workflow`. The column rules apply
  to the `requests/` and `actions/` routes only: a route of any other family is
  not classified by column. What the typed models declare needs no opt-in,
  and neither do text, owner, group, done-by, impact or urgency. The exact
  lists are in `docs/vendor-api-reference.md`, "Ticket workflow". **This is a
  deny-list, and a deny-list of columns cannot be complete**: what is not named
  is unclassified, not proven neutral.
- **BREAKING** `update_action` refuses an action id that is not a positive
  integer, `None` included: `PUT actions/{rfc_number}` is the end-action route
  on the same path, so an RFC number would not edit an action.
- **BREAKING** The spec builders changed with the guard. A spec from
  `resources.requests.build_close_ticket` or `resources.actions.build_end_action`
  names a workflow effect, so this package's transport refuses it until it is
  passed through `.allowing(...)`; code that builds one and sends it itself must
  say so. And `resources.actions.build_end_action` and `build_update_action`
  now raise `ValueError` at build time for an action id that is not a positive
  integer, where they formerly passed the id through as given.
- **BREAKING** `send()` -- the path every typed method and the client's own
  `send` go through -- refuses outright, with `ValueError` and whatever the
  method or opt-in, a path containing a dot segment (`.` or `..`), a
  percent-encoded slash or backslash, or a raw backslash: the HTTP client
  collapses a dot segment, and a server may read the others as a separator, so
  the request could reach a route other than the one that was checked. No API
  route needs one. Whether this server reads them as separators is not
  measured; the check fails closed. Document downloads (`get_bytes`,
  `stream_bytes`) are reads and are never gated.
- **BREAKING** A request is treated as a read only when its method **and** the
  value of every method-override header (`X-HTTP-Method-Override`,
  `X-HTTP-Method`, `X-Method-Override`) on the request are reads, so such a
  header cannot hide a write behind a `GET`: a request whose override header
  names a write is classified as that write, and refused if it names a workflow
  effect and the call did not allow it, whatever method it is sent as. The
  headers read are the ones that go on the wire, `config.extra_headers` with
  the request's own laid over them. Whether this API honours these headers is
  not recorded.
- **BREAKING** A write that names a workflow effect and is allowed is sent
  **once**, never retried: `close_ticket` and `end_action` formerly retried a
  429, a 5xx or a connection error when `max_retries` was above its default of
  `0`, and now raise after the first attempt. Each close inserts another
  anticipated closing action and each end ends whatever is open, so a resend
  after a lost response is not a repeat of the same request. This includes
  `end_action` on your own action. Every other request keeps its retries.

### Removed

- **BREAKING** — Python 3.10. `requires-python` is now `>=3.11`, the 3.10
  classifier is gone, and the CI and release matrices run 3.11–3.14. CPython
  3.10 reaches end of life in October 2026 (PEP 619), and `glpi_python_client`,
  whose converter `content` ports, dropped it in `524304a`. Two requirements
  that existed only for 3.10 go with it: `typing-extensions` (a runtime
  dependency on 3.10 only) and `tomli` (in `dev` and `docs`). Nothing moves on
  3.11 and later. The timestamp parser keeps the normalisation it carried for
  3.10, so it accepts and refuses the same values as before.
- **BREAKING** `EasyvistaClient.set_status` / `AsyncEasyvistaClient.set_status`
  and `resources.requests.build_set_status`. They sent the vendor CLOSE request,
  which the vendor close page documents (tier 1, re-read 2026-10-02) as
  interrupting the workflow, setting the final status, deleting the unfinished
  actions when `delete_actions` is set (otherwise, by the package's reading of
  the page, ending them) and inserting an anticipated closing action, none of it
  conditional on the status sent. The page documents final statuses only, so
  for a non-final one that is an extrapolation it neither exempts nor covers.
  A synchroniser that used `set_status` to mirror an intermediate status closed
  tickets early. The root cause was established on 2026-10-01/02 from the
  synchroniser's code (it sent the close request right after every create and on
  every status push) and from the vendor page; the drain of the open workflow
  action across such a write was measured on one ticket (2026-09-01, one
  instance, tier 4, so it may not generalise). The vendor documents no status
  setter and this package has none: a flat status update is excluded from the
  vendor's ticket update body (tier 1) and was seen to return 200 while dropping
  the status (0.2.0 entry below), and a ticket's status follows its workflow.
  `close_ticket` and `resources.requests.build_close_ticket` remain.

### Changed since the 2026-09-30 preparation

None of this reached PyPI, so it is not a break for anyone upgrading from
`0.3.0`. It matters to a caller who built against the branch.

- **The converter changed design.** The first preparation ported
  `glpi_python_client` at `4fc3bed`, built on python-markdown with its
  `nl2br`, `sane_lists`, `fenced_code` and `tables` extensions.
  `glpi_python_client` replaced that design in `917f030` with markdownify +
  mdformat inbound and cmark-gfm outbound, and this package follows it.
- **The `content` extra's dependencies changed.** `markdown` is gone, and
  `cmarkgfm`, `markdown-it-py`, `mdformat` and `mdformat-tables` are new. The
  bounds are now `beautifulsoup4>=4.15`, `cmarkgfm>=2025.10.22`,
  `markdown-it-py>=3.0,<4`, `markdownify>=1.2.3,<1.3`, `mdformat>=0.7.22,<0.8`
  and `mdformat-tables>=1.0,<1.1`. The upper bounds are deliberate, because
  the reader overrides private surfaces of `markdownify` and `mdformat`.
  `docs/content.rst` gives the reason for each bound.
- **The Markdown dialect is CommonMark with GFM tables**, not
  python-markdown's. What a caller sees:
  - A fence's language tag now survives a round trip.
  - Strong inside emphasis keeps its bold.
  - Two `<br>` in a row stay two line breaks.
  - A `<pre>` opening a list item stays code.
  - Struck text is kept as a raw `<s>` instead of losing the line.
  - `~~text~~` is literal tildes on write, as before.
  - `<javascript:alert(1)>` now becomes a live link, where python-markdown left
    it as raw markup.
- **Escapes differ.** A displayed `<` reads as `\<` rather than `&lt;`. `#4521`
  at a line start is no longer escaped, since CommonMark needs a space after
  `#`. A hard break reads as a trailing backslash rather than two spaces. Link
  targets are kept in `<...>` where they need it, and a `[` or `]` in one comes
  back percent-encoded.
- **Plain text is read as literal lines.** A memo with no HTML element used to
  pass through verbatim, so its text was read as Markdown and a typed
  `__init__` rendered bold. It is now escaped, and each line kept with a hard
  break. How EasyVista's UI displays such a memo is unverified (`O-MEMOFORMAT`).
  `plain_text_is_markdown=True` restores pass-through for your own Markdown.
- **The depth cliff moved.** With the old design it was measured at 493 levels
  on CPython 3.12–3.14. With this one it is 327 there, and 245 on 3.11.
- **The `beautifulsoup4` workaround is gone.** The old design rewrote
  self-closing void tags to dodge a defect that dropped the text after a
  `<br />` in a body that also used `<br>`. That defect no longer reproduced on
  4.15.0 (measured 2026-09-30), so the floor is now 4.15 and the workaround is
  removed.

### Upgrading

- `client.set_status(rfc, status_guid=g)` -- delete it; nothing replaces it,
  because the vendor documents no status setter (a flat status update is
  excluded from its ticket update body, and was seen to drop the status -- see
  0.2.0) and a ticket's status follows its workflow. To move a ticket through
  its workflow, end the step's open action with
  `end_action(rfc, action_id=..., allow_workflow_effect=WorkflowEffect.ADVANCES)`.
  The status that follows is the workflow's, not yours to choose. This is not
  documented on the REST page, which is silent about the workflow; it was
  measured on one instance on 2026-09-01 (2 of 2 tickets) and may not
  generalise, so re-read the ticket afterwards. To close, call
  `close_ticket(rfc, allow_workflow_effect=WorkflowEffect.INTERRUPTS, status_guid=g)`.
- `end_action` callers: pass the integer id of an action you read, never an RFC
  number, `0` or a blank. Ending your own action still needs no opt-in (see
  *Notes*), and now costs one extra item read. Ending a workflow step, or any action whose record
  shows no `WORKFLOW_ID`, needs `WorkflowEffect.ADVANCES`, and so does
  `end_all=True`.
- Code that puts a status, catalog or other named column into `extra_payload`,
  or calls `send` with a workflow route or body, now raises until it passes
  `allow_workflow_effect=`. `WorkflowEffect.UNKNOWN` means undocumented, not
  harmless: read "Ticket workflow" in `docs/vendor-api-reference.md` first.
- Code that builds a close or end-action spec with `build_close_ticket` or
  `build_end_action` and sends it through the transport itself: pass the spec
  through `.allowing(...)` first, and pass `build_end_action` and
  `build_update_action` an integer action id, never an RFC number.
- Catch `EasyvistaWorkflowEffectRefused` (or `ValueError`) where you record
  per-record failures. It is a `ValueError`, **not** an `EasyvistaError`, and
  carries no status code; it is never transient. Code that catches
  `EasyvistaError` around a close for cleanup will NOT catch it. `ValueError`
  also catches the other local refusals above.
- If you set `max_retries` above its default of `0`, a lost response to an
  allowed workflow write now surfaces as an error instead of a silent resend.
  Re-read the ticket before repeating it.
- The minor bump is deliberate: a dependant pinned `>=0.3.0,<0.4` does **not**
  pick this up, and must widen its constraint on purpose.

### Documentation

- `docs/vendor-api-reference.md` gains "Ticket workflow": what each documented
  write does to a workflow, with the vendor page quoted (tier 1), the guard's
  deny-list exactly as the code holds it, and the measurements labelled tier 4
  with their instance and date. O-CLOSE-DEFAULT is closed at tier 1: the vendor
  close page documents an omitted `status_GUID` as defaulting to the Closed
  meta-status. It was not measured here.
- The README, the user guide, the API reference and the `easyvista-client-setup`,
  `easyvista-ticket-actions` and `easyvista-ticket-workflow` skills describe the
  guard; the `easyvista-instance-discovery` skill now says `close_ticket` stops
  the workflow and is not a way to pick an intermediate status. The
  ticket-workflow skill's first gotcha is now that `close_ticket` is not a
  status setter.
- The `PostRequest.workflow_start` docstring records that the flag is a no-op
  (tier 4: two tickets identical but for it came back byte-identical, 2026-09-01,
  one instance), so `workflow_start=False` does not create a ticket without its
  workflow. The vendor create page documents no such parameter and states that
  the workflow is started; the workflow-less create is the virtual-agent route
  `requests/without-workflow`, which the guard refuses unless allowed.
- **Retracted:** that `set_status` reaches every status, as the 0.2.0 entry
  below put it ("a fresh ticket landed on exactly the status requested every
  time, non-terminal ones included") and the `RequestUpdate` docstring repeated
  it ("That route reaches **every** status, not just terminal ones"). Six status
  GUIDs were tried and each landed, but that was measured by re-reading the
  status only: the measurement never looked at the workflow or the ticket's
  open actions, and the vendor close page documents the close request as
  interrupting the workflow (tier 1). A status that landed is not evidence that
  nothing else moved, and that finding was read as a safe status setter, which
  it was not. The 0.2.0 section is left as written.
- `docs/content.rst` is a user-guide page for the converter. It covers what a
  memo holds, what each direction reads and writes, what text is escaped and
  why, and what survives a round trip and what is lost. It also covers what
  the converter does not sanitise, the dependency bounds, and the
  CVE-2025-6069 guard. The API reference gains a "Rich-text content" section.
- `docs/vendor-api-reference.md` records the memo format as tier 4 (above),
  and the vendor's MEMO and TEXT AREA form objects as tier 1
  (`docs.easyvista.com/docs/form`, read 2026-10-02). That page does not say
  which object a ticket's or an action's memo is. A second tier-1 page
  (`docs.easyvista.com/docs/service-manager-comment-log-creation`, read
  2026-10-02) sets a custom comment-log field on the request form to "Text
  area", which leans towards HTML display but is not about the built-in
  memos. It also opens `O-MEMOFORMAT` for what is not yet known:
  - how the UI displays a memo with no HTML element;
  - what the web UI's own editor writes;
  - how the UI treats the newlines between blocks;
  - what it shows for raw markup;
  - whether an empty table header row is visible;
  - whether a percent-encoded link target still resolves.
- The `easyvista-ticket-workflow` and `easyvista-ticket-actions` skills each
  gain a gotcha: a memo stores what it is sent, nothing renders Markdown for
  you, and the converter's dialect is CommonMark with GFM tables.
- `docs/installation.rst`, `docs/development.rst`, `docs/publishing.rst`,
  `README.md`, `CONTRIBUTING.md` and every skill's `compatibility` line now
  state the Python 3.11 floor.

### Notes

- What the workflow guard does not establish. It is a deny-list: the vendor's
  update pages accept every column of the ticket and action tables except an
  excluded list (tier 1), and a per-instance business rule can fire on
  any write, so a write the guard does not name is unclassified, not proven
  neutral. `end_action` tells a workflow step from your own action by
  `WORKFLOW_ID` (1500 of 1500 rows, 2026-09-02, one instance); whether an
  action created under a step by `create_action` carries one is unmeasured, and
  if it does, ending it is refused too -- the safe direction. The live checks
  in `integration_tests/test_live_workflow_guard.py` are gated: its first two
  tests read only, and the rest write and run only when
  `EASYVISTA_TEST_RUN_WORKFLOW_CENSUS=1` is set.
- **The 15 fixes on top of `glpi_python_client` `917f030`**, measured
  together on this package's synthetic corpus and on the 367-memo sample, and
  still to be proposed to `glpi_python_client`:
  1. Escapes and character references in an image's alt text are kept.
     markdown-it-py 3 leaves them as `text_special` tokens, which mdformat
     rendered as nothing.
  2. A paragraph line opening with `~~~` is escaped, because CommonMark reads
     it as a fence.
  3. A `!` that ends a text before a link is escaped, so it does not turn the
     link into an image.
  4. An alt text starting with `^` is escaped, because cmark-gfm never opens
     an image on `![^`.
  5. A `<` that mdformat leaves bare after an escaped one is escaped, so
     `<<a@b.c>` no longer becomes an autolink.
  6. A `<br>` inside inline code (`<code>`, `<kbd>`, `<samp>`) splits the
     span, and a `|` in such a span in a table cell is escaped.
  7. A table inside a heading or a link is flattened, as one inside a cell
     already was.
  8. A block inside a flattened cell stays on its link's line.
  9. A flattened cell's edge counts as a space when deciding whether `**`
     closes.
  10. `<center>` is a block, as `<div>` is, except inside `<pre>`.
  11. `<u>`, `<mark>` and `<ins>` are kept as raw tags.
  12. Ordered items are numbered in linear time, where counting every earlier
      item was quadratic, and `start` is read with `isdecimal`.
  13. The pattern that splits emphasis and links into edges and content is
      linear on runs of spaces or `<br>`. It was quadratic.
  14. A `colspan` or `start` that is not a decimal number, such as `"²"` or
      5,000 digits, degrades the memo to text instead of failing it.
  15. Every `<` after a memo's last `>` is read as text. CPython's
      `html.parser` before 3.11.14, 3.12.12 and 3.13.6 is quadratic on a run
      of unfinished tags there (CVE-2025-6069, python/cpython#135462).
- **What does not round-trip is documented, not hidden.** `docs/content.rst`
  lists both sides.
  - Markdown written and read back comes back in mdformat's canonical
    spelling. Text in angle brackets that is not a URL is lost. An e-mail
    autolink becomes a `mailto:` link, and `[`/`]` in a link target come back
    percent-encoded.
  - A memo read and written back kept every word on the 367-memo sample. A
    nested table's grid becomes text in its cell, and a header-less table
    gains an empty header row. The known holes, all synthetic and absent
    from the sample, are listed too, the ones that lose words among them.

  After one write-and-read cycle, a further one changes nothing more.
- `cmarkgfm` 2025.10.22 bundles cmark-gfm `0.29.0.gfm.13`. PyPI lists no wheel
  of that release for macOS x86_64 or Windows ARM64 (read 2026-10-02). Unless a
  later release adds one, it builds from source there, which needs a C
  compiler.
- mdformat 1.x, markdown-it-py 4.x and mdformat-gfm 1.0 were tried and are not
  adopted. markdown-it-py 4 caps the cells it fills in, which ends a ragged
  table early and turns the rest into literal pipes. Re-measure before raising
  those bounds.

## [0.3.0] - 2026-09-02

Makes the task-vs-action distinction inspectable. A GLPI comment corresponds to
an EasyVista **task**, not an action; actions carry effort and cost, so a
timeline mirrored without that distinction imports time-tracking and workflow
rows as conversation.

**Upgrading.** One breaking change, in `Action` (see `### Changed`). The minor
bump is deliberate: a dependant pinned `>=0.2.0,<0.3` does **not** pick this up,
and must widen its constraint on purpose — which is the point, because the
retyping below can change an answer silently rather than raise.

Before widening, check whether you read `action.ELAPSED_TIME`, `TIME_COST`,
`CONTRACTUAL_COST`, `START_DATE_UT` or `END_DATE_UT` off `model_extra`, or read
those keys out of a `model_dump(by_alias=True)` and treated them as strings. Both
change here. Nothing on the write side moves: `PostAction`, `PostTask` and
`ActionUpdate` are untouched.

### Added

- Five columns declared on `Action` with real types: `elapsed_time` (minutes,
  `int | None`), `time_cost` and `contractual_cost` (exact `Decimal | None`,
  parsed from the API's French decimal comma), `start_date_ut` and
  `end_date_ut` (aware `datetime | None`). They previously arrived only as
  untyped `extra="allow"` strings.

  **The `""` sentinel and `"0"` stay different answers.** `""` means the column
  does not apply to this record and maps to `None`; `"0"` / `"0,00"` means it
  applies and is zero, and maps to `0` / `Decimal("0.00")`. Collapsing the two
  destroys the only signal that says whether a record tracks effort. Measured
  over 1500 live rows: `ELAPSED_TIME` was `""` on 384 and `"0"` on 895.
- `Action.is_workflow_generated` — whether `WORKFLOW_ID` is set, i.e. whether
  the workflow engine owns the row. Clean on 1500/1500 measured rows, and the
  one structural fact in this area that holds.

  It is **not** an `is_task()`, and the package deliberately does not ship one:
  nothing on an action record says which route created it, and the
  effort-shape heuristic that looks like it should is wrong in both directions
  — 173 of 1500 rows had a `WORKFLOW_ID` with an empty `ELAPSED_TIME`, and 39
  of 49 public comments carried a non-empty one, one of them with a real
  `TIME_COST` of `99,00`. Which action types count as conversation is
  per-deployment policy and stays with the caller.
- `scripts/tests/test_no_private_instance_identifiers.py` — a guard refusing any
  private EasyVista instance identifier (hostname, domain, real catalog GUID or
  code) in a tracked file. `.gitignore` has always stated that policy in prose;
  it had no enforcement, and preparing this release put a real preprod hostname
  into `docs/vendor-api-reference.md` — a tracked file that also ships in the
  sdist — with all five gates passing, because none of them reads prose for
  this. Both a public push and a PyPI upload are irreversible, so the check is
  now mechanical. It carries its own negative control, and deliberately does
  **not** refuse the illustrative account number or the synthetic
  `EAZ_INC_000` stand-in the tracked tests already use.
- `models.common.OptionalDecimal`, the annotated type behind the two cost
  columns. Accepts either decimal separator, so a dot-configured deployment
  needs no setting, and **refuses a grouping separator** rather than guessing
  — `'1.234,56'` and `'1,234.56'` are the same amount under opposite
  conventions. Not exported from the package root.

### Changed

- **BREAKING** — `ELAPSED_TIME`, `TIME_COST`, `CONTRACTUAL_COST`,
  `START_DATE_UT` and `END_DATE_UT` are now declared fields on `Action` instead
  of `extra="allow"` extras. Three consequences:
  - `action.ELAPSED_TIME` (extra attribute access) raises `AttributeError`; use
    `action.elapsed_time`. The same for the other four.
  - They are gone from `action.model_extra`, and
    `model_dump(by_alias=True)["ELAPSED_TIME"]` is now an `int | None` rather
    than a `str`.
  - `classify_fields()` bucketing is **unchanged** — none of the five starts
    with `E_`, so all five have always landed in `.official`. What changed is
    *presence*: `.official` (and the dump) now always carries all five keys,
    `None` included, where previously a key the API did not return was simply
    absent. Code that iterates `.official` sees five more keys on a default
    `list_actions` row.
  - **`None` is now ambiguous.** These columns are not on the default
    `list_actions` projection, so on a default row every one reads `None`,
    meaning *not returned* — not the `""` that means *does not apply*. The two
    are indistinguishable once validated. Project them explicitly or read
    item-level before reading meaning into a `None`.
  - A `Decimal` in a dump is not JSON-serialisable, so
    `json.dumps(action.model_dump(by_alias=True))` raises where a cost is
    populated. Use `model_dump(mode="json")`, which renders the amount as a
    string with a `.` decimal point rather than the `,` the API sent.
  - A malformed value now raises where it previously passed through as a
    string. This is the same trade `OptionalDateTime` already makes — a wrong
    number is worse than a loud failure — and it carries the same blast radius:
    the descriptor validates a page in a list comprehension, so one bad value
    fails a whole `list_actions` call. See `O-COSTGROUP` in
    `docs/vendor-api-reference.md`.

### Documentation

- `docs/vendor-api-reference.md` records, as tier 2 read on two 2025.3
  deployments on 2026-09-02, that `/requests/{rfc_number}/tasks` is **POST
  only** and that **no task read route exists** under any spelling — the only
  timeline reads are `GET /actions`, `/actions/{id}` and
  `/actions/{id}/{comment}`. A task is written as a task and read back as an
  action, which is why there is no `list_tasks`/`iter_tasks` and why
  `create_task` returns an `Action`. `create_task`'s docstring now says so
  where a reader meets it.
- Same file, tier 4: the effort-column measurements above, and two side
  findings. `ACTION_LABEL_*` is the label of the workflow **step**, not the
  name of the action type — type 20 appeared under six different labels — so
  it is a stable type name only for the non-workflow types. And types 14, 27
  and 28 have an empty label in every language column at both list and item
  level, so those ids cannot be named through the API at all (`O-ACTIONTYPE28`).

## [0.2.0] - 2026-09-02

The first release since `0.1.0`. A `0.2.0` section was prepared and dated
2026-08-18 but never tagged or uploaded, so that work had never reached anyone;
it is merged into this release rather than left stranded, which is why this
entry is large and its date is later than the work it describes.

**Upgrading.** Five breaking changes, each replacing a silently wrong answer with
a correct one or a refusal — every one is marked `**BREAKING**` in the sections
below, with the reasoning:

- `PostAction` now requires an action type and a group, refusing locally what the
  API rejected with an HTTP 590 naming no field.
- `RequestUpdate.status_id` is gone: there is no flat status update on this API,
  and it returned 200 while dropping the status. Use `set_status`/`close_ticket`.
- `get_department_context`'s recent tickets are now projected.
- `find_departments` changed how an all-digit name and the fuzzy fallback
  resolve.

Read the `### Changed` and `### Removed` sections before upgrading; the rest of
the release is additive.

### Added

- `end_action(rfc_number, *, action_id=, end_date=, start_date=, elapsed_time=,
  doneby_mail=)` on both clients — the step `create_action` leaves undone. An
  action is born open and its text does not render in the ticket history until
  it is ended, so without this the package could create an action a person
  could not read, and the pre-release walkthrough had to reach into
  `client._transport` to finish one. Wraps the vendor's
  `PUT actions/{rfc_number}` / `end_action` route. Addressed by the **ticket**,
  not the action: the id goes in the body, and `actions/{action_id}` answers
  404 for this verb. `create_task` still needs none of it.
  - **Ending a workflow action advances the workflow** (measured 2026-09-01,
    2/2 tickets): the ticket moved *En cours* → *Résolu* and a new open action
    appeared. A control showed ending a caller-created action changed neither
    the status nor the action count. Omitting `action_id` ends *every* open
    action, which on a ticket whose only open one is its workflow step means
    resolving it.
  - `elapsed_time` is **minutes**, is not derived from the two dates (omitted,
    it stays empty), and is stored as sent even when it contradicts them (60
    against a 15-minute window) — except when `start_date` equals `end_date`,
    where it stores `0` whatever you send (3/3).
  - Dates take the instance's own `DATE_FORMAT` and are passed through as
    strings; ISO 8601 is refused with HTTP 590 "Invalid End Date" on the
    verified instance. Send `start_date` explicitly — a derived one comes back
    early by the instance's UTC offset.

- `ev_contains_filter` / `ev_starts_with_filter` take a keyword-only
  `wildcard: Literal["*", "%"] | None = "*"`. The vendor documents `~` as
  plain **Contains** (tier 1); this package measured it live 2026-08-17 on one
  instance as a *pattern* operator needing an explicit wildcard (tier 4, may
  not generalise) and defaults to that reading. On a deployment that follows
  the vendor's, the appended `*` is compared literally and the filter returns
  **zero rows with HTTP 200 and no hint** — a silent narrowing, the mirror of
  the silent widening the metacharacter guard already prevents. Pass
  `wildcard=None` there, or `wildcard="%"` for a LIKE-style backend. The
  default is unchanged, so output against the verified instance is identical.
  `_` and `[` stay refused at every setting (they are metacharacters of `~`
  itself, measured with a wildcard-free probe); `*` and `%` are now refused
  only while a wildcard is being appended.
- `languages=` on every label resolver — `resolve_reference`,
  `localized_label`, `EasyvistaModel.reference`, `TicketContext.to_markdown`,
  `aggregate_tickets`, `ticket_statistics` and `get_department_context` — so a
  deployment whose primary language is not English reorders the scan instead of
  forking. Defaults to the new `DEFAULT_LANGUAGE_ORDER`, which is the order the
  package already used.
- `DEFAULT_LANGUAGE_ORDER` and `localized_label` are now exported from the
  package root. `localized_label` was documented but not importable.
- `Action.label` — the best populated `ACTION_LABEL_<lang>` column, skipping
  untranslated `[placeholder]` values, mirroring `Department.name`. Prefer it
  over `action_label_fr`: on a single-language instance the *other* language
  columns echo the primary text in brackets, so on an English deployment
  `action_label_fr` is `"[Customer Comment]"` rather than `None`.
- `client.send(method, path, *, params=, json=, headers=)` on both clients — the
  supported route to any `api_root`-relative path this package does not wrap.
  An instance advertises around a hundred paths in its own OpenAPI document and
  this package wraps roughly ten of them; reference tables (`status`, `urgency`,
  `groups`, `locations`, `slas`), the external-table route and whole families
  such as `problems` and `known-errors` were previously unreachable without a
  fork. It shares the retry policy and the error mapping with every typed
  method, and returns the decoded JSON unchanged. An absolute URL is never
  followed: `path` always joins to `api_root`, which is what keeps the
  credential scoped to the configured instance.
- `params=` on the fifteen get/search/iter methods, layered under the resource
  builder's own parameters so a caller can add a query parameter (the vendor
  lists `formatDate`) without being able to replace the ticket filter on
  `list_actions` or the offset an `iter_*` sweep is stepping.
- `EasyvistaConfig.extra_headers` — merged over every header sent to the
  instance, for an API gateway's key or a tenant selector. An `Authorization`
  key raises at construction, in any casing, rather than silently shadowing
  `token`.
- `EasyvistaConfig.user_agent` and `DEFAULT_USER_AGENT`.
- `EasyvistaConfig.default_params` — query parameters on every JSON API
  request, under any the call itself sets. Not applied to downloads.
- `EasyvistaConfig.additional_download_hosts` — opt specific **https** hosts in
  as attachment sources, for a deployment serving them from a CDN or vanity
  hostname. A fetch from one carries no credential and no `extra_headers`: it
  goes through a second, credential-free HTTP client, because the token is
  attached to the instance client at client level and cannot be removed per
  request.
- `RequestSpec.headers`, for a single request needing a content type other than
  the client-level `application/json`.
- `PostRequest` gains the six tier-1 asset / configuration-item selectors:
  `assetid`, `assettag`, `asset_name`, `ci_id`, `ci_asset_tag`, `ci_name`. The
  wire spellings have no underscore, which is what the vendor documents — the
  documented case-insensitivity is not underscore-insensitivity.
- `PostAction` gains `action_type_guid`, `group_mail` and `parent_action_id`,
  all tier-1 optional fields the model did not declare.
- `EasyvistaConfig.datetime_input_formats` — extra `strptime` patterns tried
  only after EasyVista's own ISO-8601 form fails. Empty by default. The read
  models refuse a timestamp they cannot parse rather than guessing an instant,
  and a search validates a whole page in one comprehension, so on a deployment
  whose format differs one column fails every record on the page. Nothing is
  guessed: an unlisted format still raises, and a pattern can never change how
  a real EasyVista stamp parses because that is tried first.
- `get_ticket(fields=...)` — a projection on the item route, for when one
  column poisons the whole record. Note the verified instance's own OpenAPI
  declares `fields` on `GET /requests` but not on `GET /requests/{rfc_number}`
  (tier 2), so the item route may ignore it.
- `EasyvistaConfig.document_delete_path_style` and
  `delete_document(..., path_style=)`. The instance's own OpenAPI declares
  DELETE on **both** `requests/{rfc}/documents/{id}` and `documents/{id}`,
  marking only the second `deprecated` — so the 403 measured against the
  top-level form was a profile denial, not a missing route. The default
  `"nested"` is unchanged. `delete_document` also accepts a `Document` in place
  of its id, and `rfc_number` may be `None` under `"top_level"`.
- `get_department_comment(..., memo_field=)` and
  `get_department_context(..., memo_fields=)`. The last segment of
  `GET departments/{id}/{comment}` is a memo-field *selector* in the
  instance's own spec, not a literal, so a deployment whose department memo
  column is named differently is no longer locked out. `memo_fields` is a
  sequence, mirroring `get_ticket_context`: every resolved memo lands in
  `DepartmentContext.memos` and `note` is the first with text.
- `get_department_context` gains `recent_tickets_sort`, `ticket_fields`,
  `employee_fields`, `asset_fields` and `statistics_max_records`. Every value
  it sampled with was a literal buried in a branch; each is now a keyword whose
  default is what it sampled with before, `ticket_fields` excepted (see
  Changed). `statistics_max_records` in particular was inherited silently from
  `ticket_statistics`.
- `find_departments(..., by=)` — the columns the server-side fast path tries,
  in order. `"auto"` (the default), a single column name, an explicit sequence,
  or `[]` to skip the fast path entirely.
- `TicketStatistics.truncated` and `.population_total`, so a capped
  aggregation says it sampled rather than counted. `population_total` is the
  server's own count for the search, read off the first page at **no extra
  request**; it is counted before any client-side date window, so it is not
  comparable with `total` when one is set. `aggregate_tickets` is pure and
  offline and leaves both at their defaults.
- `DepartmentContext.degraded` and `TicketContext.degraded` — which branches
  were swallowed, as `"<branch>:<http-status>"` entries. A 403 that degraded to
  `[]` was previously indistinguishable from a genuinely empty result. Split
  with `rsplit(":", 1)`: a memo branch is itself named `"memo:<field>"`.
- `DepartmentContext.memos`, keyed by the field name requested.
- `TicketContext.to_markdown(fields=)` and the exported
  `DEFAULT_MARKDOWN_FIELDS` — the field table as `(label, column)` pairs.
  Extend rather than retype: `fields=[*DEFAULT_MARKDOWN_FIELDS, ("SLA", "SLA_ID")]`.
- **Instance discovery** — four methods that answer "what do I have to pass to
  create a ticket *here*", so no id has to be hardcoded from another
  deployment:
  - `get_api_spec(path="swagger")` reads the instance's own OpenAPI. Note the
    route answers **HTTP 201**, not 200: this client is unaffected, but code
    written beside it that gates on `status_code == 200` skips the document in
    silence.
  - `list_reference_table(path, ...)` reads any list route into
    `SearchResult[GenericRecord]`. A 403 **propagates** rather than becoming
    `[]` — an empty table is a legitimate answer, and collapsing the two would
    let a caller conclude the instance has no statuses.
  - `discover(name, ...)` resolves one reference to the ids, labels, codes and
    GUIDs in use. `STATUS` additionally gets its `STATUS_GUID` from a ticket
    sample, which is the only place one is readable and the value `set_status`
    and `close_ticket` actually address a status by.
  - `describe_instance(...)` profiles the lot into an `InstanceProfile` and
    **never raises for one part**: every gap is named in `.unavailable` with a
    machine-readable first token (`denied`, `failed`, `no-route`, `empty`,
    `truncated`).
  `IMPACT`, `SEVERITY`, `ORIGIN` and `ACTION_TYPE` have no route in the spec at
  all, so they are sampling-only by construction — what comes back is the ids
  *in use*, and a sample count is never a population count.
- `GenericRecord`, `DiscoveredReference`, `InstanceProfile`, `ReferenceSource`
  and `DEFAULT_DISCOVERY_NAMES` are exported from the package root.
  `GenericRecord` declares **no columns** on purpose: a reference table's
  response schema is tier 3, and the verified instance's own `/status` schema
  is visibly wrong (it describes an SLA-shaped object with no status id).
- `references.label_from_record` — the best human label anywhere in a
  reference-table row, matched by **suffix**. A reference table does not name
  its label column after the table: `groups` returns `GROUP_EN`, `locations`
  returns `LOCATION_FR`, `catalog-requests` returns `TITLE_EN` and `slas`
  returns `NAME_FR`. `resolve_reference` deliberately does not route through
  it — its own scan is bracket-tolerant, and sharing would be a behaviour
  change rather than a refactor.


- `EasyvistaClient.iter_actions` / `AsyncEasyvistaClient.iter_actions` page a
  ticket's **whole** action log. `list_actions` returns one page and truncates a
  longer log with no error — and because it discards the envelope's total,
  nothing in the result reveals the truncation. That is not a corner case: a
  freshly created ticket already carries about a dozen workflow-generated
  actions before anyone has commented, so a ticket with real conversation on it
  crosses a default cap easily, and the comments lost are the oldest ones.
  `iter_actions` follows `@next` until the server runs out, takes the same
  `fields=` projection, and re-applies the ticket filter on every page.
  **Caveat:** unlike `iter_tickets`, the `offset`/`@next` contract has not been
  measured on the `actions` endpoint specifically. If an instance ignores
  `offset`, page two repeats page one and the sweep will not terminate — bound
  it with `max_records` the first time you use it on a ticket whose action count
  you do not know. `scripts/validate_docs_examples.py` now checks this against a
  live instance when credentials resolve.
- `Action.action_label_fr` (`ACTION_LABEL_FR`). Already returned on the default
  list projection, it was reachable only through `model_extra` — undeclared, and
  so named by no docstring, even though `context.py` already relied on it as the
  Markdown heading fallback. Note the item-level record carries eleven language
  columns; on a single-language instance the unpopulated ones echo the
  default-language text wrapped in `[...]`. Prefer `localized_label` there.
- `resources.actions.build_search_actions` — one page of a ticket's actions with
  the envelope kept, so `@next` is visible to a pager. `build_list_actions` is
  now a thin wrapper over it that drops the envelope; the unsafe/blank
  `rfc_number` guard moved into the shared builder so neither entry point can
  bypass it.
- `EasyvistaClient.set_status` / `AsyncEasyvistaClient.set_status` set a ticket's
  status, addressed by `STATUS_GUID`. This sends the documented
  `{"closed": {"status_GUID": ...}}` body — the same request `close_ticket`
  sends, under a name that matches what it does. Despite the wire name, the
  envelope is **not** limited to closing: handed each of six different status
  GUIDs in turn, a fresh ticket landed on exactly the status requested every
  time, non-terminal ones included. Status GUIDs are per-instance configuration
  and are not portable between deployments; read one off any ticket already in
  that status (the nested `STATUS` object carries `STATUS_GUID`).
- `PostRequest.catalog_guid`. The vendor documents it as the **preferred**
  subject identifier; it had been removed on the authority of a customer
  handover note that the package cited as the vendor specification. A create
  body with neither `catalog_guid` nor `catalog_code` now raises locally
  instead of drawing an HTTP 590 whose SQL parser error names no field.
- Eleven vendor-documented create fields that `PostRequest` did not declare:
  `location_id`, `location_code`, `department_code`, `recipient_name`,
  `recipient_identification`, `requestor_identification`, `requestor_mail`,
  `requestor_name`, `parentrequest`, `phone`, `submit_date`. Tier 1 —
  vendor-documented, not verified live by this package.
- `PostRequest.workflow_start`, a twelfth field reachable the same way but
  **not** vendor-documented like the eleven above: its only source is the
  instance's own OpenAPI schema for `POST /requests` ("Optional. If true,
  starts the workflow for the created incident."), which makes it tier 3 —
  illustrative only, example-derived, not a normative contract. Treat it as
  unverified until tested against the deployment you use it on.
- `extra_payload` on every write model: an un-prefixed passthrough merged last,
  overriding declared fields and `custom_fields` alike. Every field these models
  decline to declare rests on behaviour measured against a single instance;
  `extra="forbid"` turned each of those measurements into a hard wall for every
  other deployment, and `custom_fields` could not help because it only emits
  `e_`-prefixed keys.
- `get_ticket_context(..., memo_fields=...)` and `TicketContext.memos`. The API
  models the memo name as a path segment, and the instance's own OpenAPI spec
  documents it as a selector ("Memo field type, could be comment, description";
  tier 2 — declared in the instance's OpenAPI `paths`, not vendor-documented),
  so which memo carries a ticket's body is per-deployment configuration the
  client was hardcoding. Default behaviour is unchanged. `TicketContext.description`
  / `.comment` stay dataclass fields rather than becoming properties over
  `memos`, a deliberate deviation to avoid breaking positional construction of
  a public dataclass.
- `docs/vendor-api-reference.md` — the vendor facts this package depends on,
  each tagged with the evidence behind it, plus the routes present in the
  instance's OpenAPI that the package does not implement.


- `EasyvistaClient.stream_document` / `AsyncEasyvistaClient.stream_document`
  yield an attachment's bytes in chunks (64 KiB by default, `chunk_size=` to
  change it) instead of returning them whole. Motivation: a consumer mirroring
  attachments had no choice but to buffer, because `download_document`
  materialises the whole file before it returns anything. What this removes is
  that download buffer and only that — one attachment's worth of memory, so a
  32 MB file is held a chunk at a time instead of whole. The upload leg is
  unaffected: `add_document` takes `content: bytes` and base64-encodes it, so a
  mirror that re-uploads still materialises that payload in full (see below for
  why no streaming upload is possible). Accepts exactly what `download_document`
  accepts and resolves the URL identically, so the same-origin refusal, the
  `follow_redirects` behaviour and the error mapping (a 403 is still
  `EasyvistaAuthError`, a 590 is still not retried) are the same on both paths.
  **Only the download direction streams, and that is the API's constraint:**
  EasyVista takes an attachment as base64 inside a JSON body, so `add_document`
  must materialise the whole payload before it can send anything — no streaming
  upload is possible, and the asymmetry is not an oversight here.
  **A mid-stream failure is not retried.** Opening the download is retried under
  the usual policy, and the first chunk is fetched inside that retried unit so a
  failure fetching it is still safe to restart; from that chunk onwards the
  request is committed and a transport error raises `EasyvistaConnectionError`
  rather than starting over, because starting over would re-deliver bytes the
  caller already holds. Nothing resumes a partly consumed stream, so a caller
  that must survive a mid-stream failure decides for itself whether to discard
  what it collected and ask again; `download_document` retries the whole fetch
  and stays the simpler choice for a file small enough to buffer.

- Python 3.13 and 3.14 are now tested and declared supported (classifiers, and
  the CI/release matrices, now span 3.10--3.14). No code changed: the suite
  passes unmodified on both, with the same statement count and coverage as on
  3.10, and the generated `_sync/` tree regenerates byte-identically under each
  interpreter's tokenizer.
- `.github/workflows/release.yml`: releases are built and published to PyPI by
  CI when a GitHub release is published, using Trusted Publishing (no API token
  in the repository). The workflow re-runs the test matrix and the quality gates,
  refuses to build when the release tag, `pyproject.toml` and
  `easyvista_python_client.__version__` disagree, runs `twine check`, and then
  triggers a Read the Docs build for the release. `workflow_dispatch` rehearses
  everything except the upload. See `docs/publishing.rst`.
- `skills/`: eight Agent Skills covering client setup, search syntax, tickets,
  ticket actions, documents, assets, the directory and reporting/context, with
  an index in `skills/README.md`. Shipped in the source distribution, not in
  the wheel.
- `scripts/tests/test_skills_contract.py`: checks every skill's frontmatter and
  code snippets against the real public API, so a rename fails CI.
- Public `filters.py`: `ev_equals_filter`, `ev_in_filter`, `escape_ev_value`, and
  `is_safe_ev_value` for building EasyVista `search` expressions safely.
- `ev_since_filter` / `ev_between_filter` — the interval grammar
  (`FIELD:(a;b)`) that is the only server-side range filter this API honours.
  EasyVista has no comparison operator (`>=`, `BETWEEN`, `[a TO b]`…): either
  rendering is silently dropped or, if it keeps `FIELD:"value"` syntax while
  embedding the operator in the value, raises HTTP 590 as a type mismatch.
  Neither ever narrows a result, which is why these builders exist.
- `ev_contains_filter` / `ev_starts_with_filter` — `~` with an explicit
  wildcard (`*` or `%`; both work identically). A bare value under `~`
  degenerates to exact match, which these builders avoid by construction.
  A value containing any of `*`, `%`, `_` or `[` raises `ValueError`: all four
  are metacharacters to `~` (`_` matches any single character, `[` opens a
  character class — measured live: replacing one character of an RFC that
  matched 1 row with `_`, or with `[0-9]`, matched 9), and no escape for them
  exists (`\_` is compared literally). Refusing beats silently matching records
  the caller did not ask for, which matters because `_` is pervasive in
  EasyVista codes: `ev_contains_filter("ASSET_TAG", "LAPTOP_01")` would
  otherwise also match `LAPTOP-01` and `LAPTOP001`, with HTTP 200 and no hint.
- `parse_ev_datetime` / `format_ev_datetime` (new `timestamps.py` module) —
  parse an EasyVista timestamp to an aware `datetime` and render one back to
  the literal the search grammar and the wire format both accept.
- `Request` now declares fields that were previously reachable only as untyped
  `extra="allow"` data — each verified present on live single-ticket GETs:
  `title`, `request_id`, `external_reference`, `sd_catalog_id`, `urgency_id`,
  `impact_id`, `severity_id`, `request_origin_id`, `department_id`,
  `location_id`, `requestor_id`, `recipient_id`, `owner_id`, `submit_date_ut`,
  and `last_update`.
- `RequestUpdate.title` — a ticket's title can now be changed after creation
  (`PUT /requests/{rfc}`), not only set at create time.
- `RequestUpdate` now also carries `impact_id`, `owner_id` and
  `external_reference` (capped at 50 characters — bisected live: 50 is
  accepted, 51 is rejected). `severity_id`, a writable priority field, and
  `urgency_id` are deliberately still absent; see the `O-590-PARTIAL` note.
- `EasyvistaClient.download_document` / `AsyncEasyvistaClient.download_document`
  fetch an attachment's bytes. An absolute download URL is followed only when
  its scheme and host match the configured `server`: every request carries the
  instance's Bearer token, so a URL naming another host is refused rather than
  followed.
- `Request` now declares the official time-limit fields as typed attributes:
  `creation_date_ut`, `max_resolution_date_ut`, `expected_date_ut` and
  `end_date_ut` (timezone-aware `datetime`, parsed the same way as the other
  timestamps below), plus `sla_id` (int) and `time_used_to_solve_request` (a
  string on every ticket checked, never an int, so no int branch is declared).
  The instance-specific `E_GTR_*` / `E_GTI_*` family stays undeclared and
  reachable through `classify_fields().custom`.
- `EasyvistaClient.get_action` / `AsyncEasyvistaClient.get_action` fetch a single
  action. The item-level record carries Memo links that `list_actions` omits —
  including `DESCRIPTION`, which is where an action's note text actually lives.
- `Action.description` and `Action.href`, plus an `action_id` derived from `href`
  when the API omits it. The derivation is deliberately narrow: it uses `href`'s
  trailing segment only when that segment is numeric, which is the case for an
  item-level `GET actions/{id}`, and it never overwrites an `ACTION_ID` the API
  did send. It does **not** fire for a create response — `POST
  requests/{rfc}/actions` echoes an HREF naming the **parent request**, so the
  tail is an RFC number rather than an id. A created action's id is therefore not
  recoverable from its create response at all; diff `list_actions` across the
  create to identify it (verified live).
- `list_actions(fields=...)` — project timestamps and author onto the list and
  read a whole **page** of action metadata in one request instead of one item
  fetch per action. Three silent footguns come with it: `"*"` is not a wildcard
  (it reduces to `ACTION_ID` alone), a dotted path (`DESCRIPTION.HREF`) is
  silently dropped, and `list_actions` returns **one page and does not
  paginate** — a ticket with more actions than `config.default_max_rows` is
  truncated with no error, and the call discards the envelope's total so the
  caller cannot detect it. That is not a corner case: a freshly created ticket
  already carries about twelve actions, most of them workflow-generated. The
  same cap therefore truncates `get_ticket_context`'s action log and
  `TicketContext.to_markdown()`'s rendering of it. `list_actions` now sends
  `config.default_max_rows` explicitly, the way every sibling search does, so
  the cap is the client's and can be raised; real pagination is a follow-up.
- `Action` now declares its timestamps (`created_at`/`CREATION_DATE_UT`,
  `updated_at`/`LAST_UPDATE`), author (`done_by_id`) and workflow context
  (`action_type_id`, `group_id`, `request_id`, `action_number`, `stage_id`,
  `workflow_id`, `parent_action_id`) — verified live 2026-08-17. Availability
  on the LIST endpoint is not uniform across these; pass `fields=` to project
  the ones a default list row omits. Note the naming diverges from the two
  models already shipped: `Action.created_at`/`updated_at` alias the same wire
  columns that `Request` and `Employee` expose as
  `creation_date_ut`/`last_update`. The wire aliases are identical on all three,
  so code spanning record types should reach the value through
  `classify_fields()` / `.reference()` rather than a shared attribute name —
  `getattr(record, "last_update")` raises `AttributeError` on an `Action`.
- `update_action` and `delete_document`, with `ActionUpdate`. `PUT
  actions/{id}` edits an action's note (verified live by re-reading it
  afterwards, not by trusting HTTP 200); an action can be edited but not
  deleted (`DELETE actions/{id}` is refused with HTTP 403). `DELETE
  requests/{rfc}/documents/{document_id}` removes an attachment — the
  top-level `DELETE documents/{id}` returns HTTP 403.
- `get_ticket_context(..., resolve_action_bodies=True)` resolves each action's
  note text. Pass `False` to skip it — it costs two extra requests per action.

### Changed

- **BREAKING**: `PostAction` now requires an action type and a group, the same
  way `PostTask` always has and on the same vendor sentence ("Required:
  `action_type_id`, and one of `group_id` / `group_mail` / `group_name`").
  `PostAction()` used to construct fine and ship `{"action": {}}`, drawing an
  HTTP 590 that named no field; it now raises at construction with a message
  that names what is missing. A body supplying either through `extra_payload`
  satisfies the guard.
- `PostAction.action_type_id` and `.group_id` widen from `int | None` to
  `int | str | None`, matching `PostTask`. They had diverged for no recorded
  reason, so a non-numeric id worked through `create_task` and failed through
  `create_action`. Purely permissive.
- `Asset.asset_id` and `.status_id` accept EasyVista's `""` sentinel
  (`OptionalInt`), as every other read model already did. A CMDB row with an
  unset `STATUS_ID` used to fail the whole page, and inside
  `get_department_context` it failed the whole bundle.
- `Request.time_used_to_solve_request` and `Document.document_id` widen to
  non-coercing `str | int | None`. Both were typed from a single observation of
  a single instance; an instance sending the other form failed the record, and
  for documents that meant every attachment on the ticket.
- `PostAsset.catalog_id` and `.status_id` accept `int | str`, coercing a
  numeric string to the number the instance's own create example shows and
  passing a non-numeric value through as written.
- The required-field guards on `PostRequest`, `PostAction` and `PostTask` now
  read the body `to_api()` will actually send rather than the declared
  attributes, so a field supplied through `extra_payload` satisfies them.
  Previously `PostRequest(extra_payload={"CATALOG_GUID": ...})` was refused
  even though it ships exactly what the vendor documents as a complete create.
- An unknown key on a write model now names itself and points at
  `extra_payload`, instead of pydantic's bare "Extra inputs are not permitted".
  The message stops short of promising the write will work: on this API an
  exclusion is usually a measured misbehaviour, and a 200 is not a receipt.
- **BREAKING**: `get_department_context`'s recent tickets are now **projected**
  with `RECENT_TICKET_FIELDS`. The previous default sent no `fields=` at all,
  and on the verified instance the unprojected list projection returns `TITLE`
  present but **empty** (tier 4 — 400 tickets scanned, zero with a populated
  title), so `recent_tickets[i].title` was `None` for every caller. Projecting
  fixes that but narrows the rest: a caller reading a column outside the seven
  — a custom `e_*`, `DEPARTMENT_ID`, `URGENCY_ID` — off a recent ticket loses
  it. `ticket_fields=None` restores the exact previous request.
- **BREAKING**: `find_departments` with an all-digit name now tries
  `DEPARTMENT_CODE` before `DEPARTMENT_ID`. A department whose code is all
  digits was previously looked up as an id, returning a **different department
  with HTTP 200 and no hint** — that is the bug being fixed. Where no such code
  exists the result is identical and one extra request is spent.
  `by="DEPARTMENT_ID"` restores the old lookup exactly.
- **BREAKING**: `find_departments`' fuzzy fallback now folds accents and
  compatibility forms (NFKD + `casefold`), so it can return **more** departments
  than before. It is strictly more permissive — no name that matched stops
  matching — and it is what makes an unaccented search term reach an accented
  label, which it could not do on an instance whose department names are French.
- **Envelope matching is now case-insensitive**, over the same fixed candidate
  list and in the same priority order — never a scan of whatever keys the
  payload carries. Envelope casing is not stable across deployments: the
  verified instance answers a capital-D `Documents` where its own OpenAPI
  examples spell every envelope lowercase. A matched list must also be empty or
  hold at least one dict, so a scalar list under an envelope name
  (`{"REQUESTS": ["a", "b"]}`) falls through to the bare-record reading instead
  of silently returning `[]`.
- Corrected several docstrings that read an HTTP 403 as a permission verdict.
  This API answers 403 for a path that does not exist as well as for one a
  profile denies, so the status code alone never distinguished them. There is
  no nested `requests/{rfc}/actions/{id}` route and no DELETE verb on
  `actions/{id}` — those are topology facts from the instance's own OpenAPI
  document, not restrictions. The conclusions were right; the reasons were not.
  A route table now records them in `docs/vendor-api-reference.md`.


- **A `[bracketed]` untranslated label no longer wins over a real sibling
  translation.** `references._nested_label` scanned `_EN`/`_FR`/`_PATH` and
  accepted any non-empty string, while `localized_label` fifty lines below
  already knew six language columns and already rejected placeholders — two
  incompatible policies in one module. They are now one. Affects
  `TicketContext.to_markdown`'s Status/Department/Location/Catalog rows,
  `TicketStatistics.breakdowns` keys, and `record.reference(name).label`. On a
  single-language instance this only ever improves the value: the string
  rendered before was a bracketed echo of the text now returned. It can never
  *delete* output — a record whose every language column is a placeholder still
  yields what it always yielded. A caller keying a dashboard on the exact old
  string sees that key change.
- A usable non-English/non-French language column now beats `_PATH`, which was
  previously the third and last rung.
- `easyvista_python_client._fields._label` is removed (private, unexported). Its
  one caller now resolves labels through `references`, so the package has one
  placeholder rule and one language order rather than three.
- `EasyvistaConfig.verify_ssl` accepts a CA-bundle path or an `ssl.SSLContext`
  as well as a bool, matching what `httpx` has always accepted. A corporate
  private CA no longer reads as though disabling verification were the only
  option. Runtime behaviour is unchanged; this widens the annotation.
- Requests now carry `User-Agent: easyvista-python-client/{version}` instead of
  the underlying HTTP library's default, so the integration can be identified in
  an instance's access log and whitelisted by a WAF operator. This is the only
  change to the wire.
- `EasyvistaConfig.__hash__` covers the scalar identity fields only. The hash
  the dataclass would generate spans every field and raises `TypeError` once a
  mapping field is non-empty; `__eq__` still compares every field.


- **The wire form changed for a caller who passes an id as a numeric string.**
  Widening a `PostRequest` field from `int` to `int | str` is not purely
  additive, and the entries above previously implied it was: pydantic's smart
  union keeps the exact type match where the old `int` field coerced. So
  `PostRequest(origin="7")` used to send `7` and now sends `"7"`, and the same
  is true of `department_id` and `recipient_id`, widened in this release for
  the same reason. The vendor documents all three columns as **strings**
  (tier 1, `docs/vendor-api-reference.md`), so the string form is the
  documented one and there is nothing to normalize towards. An id was measured
  accepted in either form on one instance (tier 4, 2026-08-25), so on that
  deployment this changes the bytes and not the outcome — but a deployment that
  discriminates on JSON type would see a behaviour change. Pass an `int` to get
  the old bytes.
- **`PostRequest.impact_id` is the exception, and it coerces again.** It is
  declared `Field(union_mode="left_to_right")` with `int` first, so
  `impact_id="28"` reaches the wire as `28`. The vendor documents this column
  as an **integer** (tier 1), which is the form worth normalizing towards; the
  `str` branch exists so a caller who quotes the value is not rejected, not so
  that the quoted form ships. A non-numeric string is still accepted and passes
  through as written, so nothing previously accepted is refused now. (Between
  the widening and this entry `impact_id="28"` did ship as `"28"`; both changes
  fall in this same unreleased section, so no release carried it.)
- **`extra_payload` overrides a declared field across letter case.** The vendor
  documents the ticket *create* body's field names as case-insensitive (tier 1,
  `docs/vendor-api-reference.md`); the other write bodies are assumed to match
  it, which is the safe assumption in either direction here. Against that, the
  exact-key merge broke the escape hatch's own promise: `PostRequest(urgency_id=8,
  extra_payload={"URGENCY_ID": "4"})` put **both** spellings on the wire with
  conflicting values and left the winner to the server. An `extra_payload` key
  now replaces any declared or `custom_fields`-produced key it matches when
  case is ignored, and `extra_payload`'s spelling and value are what ship. The
  `ALL_CAPS` form is the likely one, not a corner case — it mirrors the read
  side, which is where callers copy names from. This is a merge rule: a
  collision is never an error.
- **Live-test credential renamed** (contributor-facing; the published package is
  unaffected). `EASYVISTA_TEST_USER` / `secrets/easyvista_test_user` are now
  `EASYVISTA_TEST_ACCOUNT` / `secrets/easyvista_test_account`. The value never
  was a login: it is the EasyVista **account**, the instance identifier that
  forms the `{account}` path segment of `https://host/api/{version}/{account}`
  (a number such as `50004`), and it feeds `EasyvistaConfig.account`.
  Authentication is the Bearer token alone. The old name is **not** accepted as a
  fallback — `integration_tests/`, `scripts/validate_docs_examples.py` and
  `scripts/validate_live_content_fidelity.py` now abort with a message naming the
  replacement if it is still configured, because silently honouring it would
  preserve exactly the misreading the rename removes. Rename your local file;
  `secrets/` is gitignored as a whole directory, so the new name stays ignored.
  Note the value is consulted **only** when the URL is a bare host — a full API
  root already carries the account, and most setups never read it at all.


- **BREAKING:** Read-model timestamps are now timezone-aware `datetime`
  instead of `str`: `Request.submit_date_ut`, `creation_date_ut`,
  `max_resolution_date_ut`, `expected_date_ut`, `end_date_ut`, `last_update`,
  and `Employee.last_update`. EasyVista returns ISO 8601 with an explicit UTC
  offset and millisecond precision (verified live 2026-08-17), so parsing is
  no longer left to callers. An unset date (`""` on the wire) is `None`. Write
  models are **unchanged** — the accepted write format for a date is still
  unverified. Migration: drop your own parsing; to rebuild a search literal
  use `format_ev_datetime(value)`, or pass the `datetime` straight to
  `ev_since_filter`. One more consequence, easy to miss: a record dump is no
  longer directly JSON-serialisable. `model_dump()` and `classify_fields()`
  now yield `datetime` objects for these columns, so
  `json.dumps(ticket.classify_fields().official)` raises
  `TypeError: Object of type datetime is not JSON serializable` where it used to
  work — pass `model_dump(mode="json")` on any path that caches, exports or logs
  a record as JSON. `classify_fields()` takes **no arguments**, so `mode="json"`
  cannot be applied to it: render its values with `format_ev_datetime` before
  serialising, or re-key a JSON-mode dump by the bucket's keys
  (`dumped = ticket.model_dump(mode="json", by_alias=True)`, then
  `{k: dumped[k] for k in ticket.classify_fields().official}`).
  **Scope note — the `0.1.0` boundary is ambiguous, read both.** Relative to
  the `## [0.1.0] - 2026-07-15` release **commit** (`6df6a75`), only
  `Employee.last_update` is a pre-existing field — the six `Request` fields
  above were themselves first declared later, during this 0.2.0 cycle
  (see `Added`), so under that reading only one field is retyped out
  from under a shipped release. But the `0.1.0` **git tag** currently resolves
  to a later commit (`3216a33`, 2026-08-04, 117 commits after the release
  commit), at which all six `Request` fields and `Employee.last_update` were
  already declared as `str | None`. Anyone who installed or pinned against the
  `0.1.0` tag therefore sees **all seven** fields change type, not one — check
  which commit your `0.1.0` actually resolves to before assuming the narrower
  case.
- **Documentation correction:** the `search` operator `~` was documented as
  exact-match-only, identical to `:`. Measured live, `~` **is** a pattern
  operator — it needs an explicit wildcard (`*` or `%`, both work identically)
  to act as one: `~"*260817*"` matched 33 rows and `~"I26081*"` matched 32,
  while `:"I26081*"` matched 0, because `:` never expands a wildcard. Without
  one, `~` degenerates to exact match, which is exactly what the earlier
  tests observed and over-generalised from. Examples implying substring
  matching with a bare value (`ASSET_TAG~LAPTOP`) were wrong and have been
  replaced with `ev_contains_filter("ASSET_TAG", "LAPTOP")` →
  `ASSET_TAG~"*LAPTOP*"`. `*` and `%` are not the only metacharacters either:
  under `~`, `_` matches any single character and `[` opens a character class
  (both measured live). The unverified `!~` / `!` / `is_null` /
  `is_not_null` operators are still not documented as fact.
- **Documentation correction:** the README's and user guide's tutorial examples filtered with
  `ev_equals_filter("STATUS_EN", "Open")`. `STATUS_EN` is a sub-key of the nested `STATUS`
  object, not a top-level column, so EasyVista silently ignored the condition and every example
  returned *all* tickets, not just open ones. This was a documentation defect, not a library bug
  — the library does not special-case field names, so nothing in the shipped code was broken.
  Replaced with `ev_equals_filter("STATUS_ID", 3)` throughout, and the user guide now documents
  which returned fields are actually searchable and the third (HTTP 590 type-mismatch) search
  outcome.
- `AsyncEasyvistaClient.get_ticket_context` and `get_department_context` now issue their
  independent sub-requests **concurrently** instead of one after another. The async client
  previously awaited every call in sequence, so it was no faster than the synchronous one
  (measured against a live instance on a ticket with 19 actions: 14.65s async, 13.44s sync,
  5.31s after this change). Same requests, same results, same degradation on 403/404 — only
  the issue order changed. Peak in-flight is 4 sub-resource requests then at most 8
  concurrent action-body resolutions for a ticket, and 7 branches for a department.
  Two deltas worth knowing: on a **failing** bundle the siblings already in flight are
  awaited before the error propagates, so an error path can issue more requests than it did
  before (bounded by the fan-out width, and all of them reads); and when two branches fail,
  the exception raised is the first in source order — the one the sequential version would
  have raised — rather than whichever failed soonest. `create_tickets` stays deliberately
  sequential: those are writes, and a mid-batch failure must leave a knowable prefix.
- `TicketContext.to_markdown()` now titles a lone narrative block `## Description` whichever
  memo it arrived in. A ticket's body does not always live in `DESCRIPTION` — on the verified
  instance that memo is unused and `COMMENT` carries the body (and `RequestUpdate.description`
  writes `COMMENT` on any instance), so the rendered document titled a ticket's main text
  "Comment", which misleads an LLM or a RAG chunker splitting on headings. The renderer no longer
  assumes either mapping: when only one memo has text it is the body and is titled
  `## Description`; when both do, the distinction is real and each keeps its own heading, byte
  identical to before. An instance that populates `DESCRIPTION` is unaffected. The
  `TicketContext.description` / `.comment` attributes are unchanged and still name their
  source memo.
- **Documentation of observed behaviour, not a code change:** a `description` supplied to
  `PostRequest` at create time is not readable back through either the `DESCRIPTION` or the
  `COMMENT` Memo on the verified instance. `RequestUpdate.description` writes the ticket's
  `COMMENT` Memo, not `DESCRIPTION` — verified live by re-reading the memo after a write, not
  by trusting HTTP 200. Nothing is claimed here about how often `DESCRIPTION` is populated on
  an instance: an earlier reading of that (`0/15` sampled tickets) is explicitly withdrawn by
  the DESCRIPTION-sampling correction under `Fixed` below. Read the body
  text back with `TicketContext.comment` (or `resolve_memo("requests/{rfc}/comment")`
  directly), not `Request.description`. Both fields stay as they are; nothing was renamed.
- `Request.status_id`, along with the model's other numeric identity/classification fields, now
  uses an `OptionalInt` type that tolerates the API's `""` for an absent numeric; `status_id`
  previously raised a validation error on that value.
- `get_department_context` now raises `ValueError` for a blank or unrenderable `department_id`
  rather than building a malformed search (defence in depth; not a demonstrated exploitable path).
- The synchronous client is now **generated** from the asynchronous one with
  `unasync`. `easyvista_python_client/_async/` is the only hand-written client
  source; `_sync/` is produced by `python unasync_build.py`, checked in, and
  verified in CI. Sync/async parity is enforced by a build gate instead of by
  convention.
- **Internal module paths moved.** `easyvista_python_client.client` and
  `easyvista_python_client.async_client` no longer exist. Import from the
  package root instead — `from easyvista_python_client import EasyvistaClient,
  AsyncEasyvistaClient` — which is unchanged and has always been the supported
  surface. `easyvista_python_client._transport.RequestSpec` is also unchanged.
- `EasyvistaClient.ticket_statistics` now collects its page of tickets into a
  list before aggregating, rather than streaming the iterator. No behavioural
  difference at the default `max_records=100`; at `max_records=None` peak
  memory is now proportional to the result set.
- `EasyvistaClient.get_ticket_context` now lists documents before resolving
  action bodies, rather than after. The same requests are issued and the
  result is identical; only their order on the wire changed.

### Removed

- **BREAKING**: `RequestUpdate.status_id`. There is no flat status update on this
  API and this field never worked. Sent alone the PUT is rejected 590/2013; sent
  beside any other field the PUT returns **200, applies the other field, and
  drops the status in silence** — measured on one ticket, title updated,
  `STATUS_ID` unchanged. A write that reports success and stores nothing is worse
  than one that fails, so the field is gone; `extra="forbid"` now makes
  `RequestUpdate(status_id=...)` raise at construction. Use `set_status`.


- **Breaking:** `PostRequest.catalog_guid` and `Request.catalog_guid` are gone.
  `CATALOG_GUID` is absent from every sampled live ticket (0/25 single-ticket
  GETs), from the documented create body, and from the vendor field inventory —
  it could never populate. `PostRequest(catalog_guid=...)` previously validated
  and was sent to the API; it now raises (`extra="forbid"`) instead of being
  silently accepted. Use `catalog_code` to name a catalog on create.
  **Update, recorded here rather than silently edited into the entry above:**
  `PostRequest.catalog_guid` was restored in `[Unreleased]` — the vendor
  documents it as the **preferred** subject identifier, and the removal above
  rested on a customer handover note the package had cited as the vendor
  specification, not on the vendor docs themselves. `Request.catalog_guid`
  remains gone, correctly: `Request` is a read model, `CATALOG_GUID` was never
  returned on any sampled ticket, and `test_request_has_no_catalog_guid_attribute`
  now pins its absence.

### Fixed

- Two retractions in `PostAction`'s docstring, both measured 2026-09-02 by
  re-reading the record after ending rather than trusting the write:
  - It said ending **clears** `GROUP_ID` ("the record moves from
    assigned-to-a-group to done-by-a-person"). It does not — the group survived
    on an ended workflow action (57) and on an ended caller-created one (3, the
    value passed at create).
  - It said "**This package does not implement it**" of ending. It does now.
- `STATUS_ID_ON_TERMINATE` is documented: it records the status the *ticket*
  took when the action ended, and is empty while the action is open, so it
  reports what happened rather than predicting it.


- **`get_ticket_context` dropped the body of actions a reader can see.**
  `_resolve_action_body` resolved only the `DESCRIPTION` memo, leaving
  `COMMENT` an unresolved href dict — which made `TicketContext.to_markdown`'s
  `isinstance(action.comment, str)` fallback unreachable on every item-level
  record. The EasyVista UI renders one text field per action, `DESCRIPTION`
  falling back to `COMMENT` when it is empty (measured in the UI 2026-09-01,
  one instance, Service Manager 2025.3), so an action whose description was
  empty exported as a heading with no body while the ticket on screen showed
  the comment. `COMMENT` is now resolved under exactly that condition — one
  extra request only when `DESCRIPTION` comes back empty, so a populated
  description costs nothing.
- **The docs taught an invisible write.** "Internal vs. customer-facing
  comments" in the user guide, and the matching section of the actions skill,
  presented `description` and `comment` as two *independent* channels and gave
  as their worked example a `PostAction` putting the internal note in `comment`
  beside a populated `description` — precisely the shadowed case, where the
  text is stored, reads back through the API and is shown to nobody. Both now
  state the shadowing rule and write human-facing text to `description`.
  `comment` is not the private channel; visibility is the action type.
- **Retracted: ending an action is not blocked.** `PostAction`, both clients'
  `create_action`, the actions skill, the user guide and `CLAUDE.md` all said
  `PUT actions/{rfc_number}` returned `590 Action not found` for every
  documented form and read that as an instance or profile restriction to raise
  with an administrator. Measured 2026-09-01: ending an **open** action
  succeeds. The 590 is what the route answers when no open action matches —
  replaying it against an already-ended one, for instance. The same measurement
  fixed the surrounding details: `end_date` takes `dd/mm/yyyy hh:mm:ss` (ISO
  8601 is refused `590 "Invalid End Date"`), `elapsed_time` is minutes, an
  explicit `start_date` is stored faithfully while a derived one is early by
  the instance's UTC offset, and the path segment is the RFC number — an
  action id there answers 404.
- **`create_action`'s refusals were attributed to the wrong cause.** The
  docstring called creation "gated by the workflow's current stage". It is
  parent resolution: the route needs exactly one **open** action on the ticket
  (0 → `Parent action not found or incorrect`, 1 → succeeds, ≥2 → `Ambiguous
  query : many parent actions found`), and an explicit `parent_action_id`
  naming an open action works at any count. A status change ends the ticket's
  open actions, which is why a body accepted earlier is refused later — the
  stage is not itself the gate, and the error messages were literal all along.
- **The action-type documentation contradicted itself.** The user guide and the
  actions skill each stated the visibility rule correctly and then retracted it
  a dozen lines later ("there is no naming convention to pattern-match", "they
  carry no visibility meaning"), and both printed `INTERNAL_NOTE_TYPE_ID = 20`
  — a number that appears in no test, probe or fixture and predates the
  measurement that established 94/95. The `20` is deleted rather than replaced
  with another invented one. The corrected text distinguishes the two halves
  that are both true: the instance's OpenAPI declares **no `action-types` route
  at all**, so there is nothing to enumerate and nothing for an administrator
  to unblock — and every action record still carries `ACTION_TYPE_ID` beside
  translated `ACTION_LABEL_*` columns, so the ids are recoverable from the
  data. `discover("ACTION_TYPE")` now does that sampling.
- **The actions skill taught `create_action` for comments.** Its front matter,
  Procedure and first worked example all reached for the verb that creates an
  action *open* — a pending row whose text the UI does not display — while the
  skill's own headline said to use `create_task`. A Procedure is executed
  verbatim by an agent, so this was the highest-value correction in the set.
  The guide's end-to-end example was labelled "add a comment" and called
  `create_action` too.
- **Nothing documented how to obtain the one mandatory create field.** A new
  guide subsection covers `catalog_code` / `catalog_guid`, including the trap
  that `reference("CATALOG_REQUEST").id` resolves to `SD_CATALOG_ID`, which
  `PostRequest` accepts under no name at all. A 403 on `/catalog-requests` is
  now reported as a **grant to ask for** rather than an impossibility: the
  route is declared in that same deployment's spec.
- `origin` is taught as the channel **name** the vendor documents (`"Phone"`),
  not as an id. It is the one create field with a portable, human-readable
  form; the int that was measured accepted stays in a parenthetical, and every
  live-hitting caller keeps it.
- A new **"First steps on your instance"** section is now section 2 of the user
  guide rather than section 20 of 23, and gives the order to discover a
  deployment's values in — a reader needs it before they write anything.
- `close_ticket`'s "omitting `status_guid` closes to the instance's default
  *Closed* meta-status" is **retracted to an open question** in the guide and
  in both docstrings that carried it. It is not recorded in
  `docs/vendor-api-reference.md` and no live test exercises the omitted form —
  every one passes an explicit `status_guid`. Recorded as O-CLOSE-DEFAULT.
- `models/action.py` held the last copy of the retracted bracket rule ("the
  brackets carry no other meaning"). A new test pins the half that nothing
  guarded: a bracketed **suffix** on distinct text survives `localized_label`,
  where a wholly-bracketed placeholder is discarded.


- **The `create_action`, `create_task` and `close_ticket` parsers now name
  their envelope.** All three called `extract_records(data)` with no envelope
  key, so a deployment echoing the created record under an `actions` wrapper
  handed `model_validate` the wrapper itself — and `extra="allow"` accepted it
  silently, yielding a well-formed record with every declared field `None`.
  `close_ticket` worked only because `"requests"` happened to sit in a
  hardcoded fallback list belonging to no resource in particular.
- **The `add_document` parser read its response by a different rule than
  `list_documents`.** It used the case-sensitive `extract_records` while the
  list parser was already case-insensitive — for the same resource on the same
  instance, the one known to answer a capital-D `Documents`. A create echoed
  that way produced an all-`None` `Document` built from the wrapper.


- **Documented how a comment actually works, retracting two wrong claims.** This
  entry previously said "this API has no private-comment feature" and that the
  API "cannot reveal" which action types are internal. Both were wrong, and the
  second was a *correction that deleted a true finding*. Measured live
  2026-08-28 on one instance:
  - **A comment is an action that has been ENDED.** An action is a unit of work:
    created open (a task to do), then ended (work reported). Only an ended action
    appears in the ticket history with its text visible; an open one renders as a
    pending row with no body, which reads as though the text vanished. Ending
    sets `START_DATE_UT`, `END_DATE_UT`, `ELAPSED_TIME` and
    `STATUS_ID_ON_TERMINATE` and fills `DONE_BY_ID`. None of those can be set on
    create — they return HTTP 200 and are dropped. (This bullet also said ending
    **clears** `GROUP_ID`; it does not — see the retraction above.)
  - **Ending is vendor-documented, and it works.**
    `PUT actions/{rfc_number}`, body wrapped in `end_action`, dates in the
    instance's own format. This bullet previously said every documented form
    returned `590 Action not found` and read that as an instance/profile
    restriction. That was wrong: the 590 is what the route answers when no
    *open* action matches, such as replaying it against one already ended. It is
    implemented as `end_action` — see the entry at the top of this release.
  - **Visibility is by action type, and the labels do say which.** Type 94 is
    `Commentaire [Public]` / `Customer Comment`; type 95 is
    `Note Interne [Privé]` / `Internal Note`. Ids are per-deployment, but they
    are **discoverable**: `GET action-types` is 403, yet every action record
    carries `ACTION_TYPE_ID` beside translated `ACTION_LABEL_*` columns, so one
    `GET actions` recovers the types in use.
  - **The bracket "correction" was itself wrong.** Two conventions exist and mean
    opposite things. A whole label bracketed and echoing another language
    (`EN='[Analyse et résolution]'`) is an untranslated placeholder, which is why
    `references.localized_label` discards it. A bracketed *suffix* on distinct
    text with genuine sibling translations (`FR='Commentaire [Public]'` beside
    `EN='Customer Comment'`) is a real visibility marker. The earlier correction
    generalised the first pattern over the second and removed an accurate claim.
  No release carried any of the wrong versions.
- `PostRequest`'s docstring claimed a ticket "needs at minimum `catalog_code`
  plus `title`". That was wrong in a way that cost real debugging time. **Send
  the whole documented create body** — `catalog_code`, `origin`, `title`,
  `description`, `department_id`, `urgency_id`, `impact_id`. The full body is
  accepted everywhere tried; the same body minus those ids is accepted on some
  catalogs and rejected on others with the *identical* remaining bytes. The
  rejection's message is a bare **SQL parser error** naming no field
  (`=(1,35) expected token:( * + - . IDENTIFIER CASE NOT JOIN ...`), which reads
  like a server-side defect and is not one — it is what an under-specified create
  looks like here. Every id in that body was verified to persist by reading it
  back under an explicit projection (these columns are absent from the default
  projection, like `TITLE`, so an unprojected read shows `None` regardless).
- Documented that **a rejected create may still have created the ticket**: 12
  attempts returned 3 `RFC_NUMBER`s and afterwards all 12 tickets existed. A 590
  therefore means *possibly created*, never *not created* — retrying duplicates,
  and the caller never learns the id. The `external_reference` marker does
  survive the failed insert and is searchable, which is the only way to reconcile
  such an orphan.
- `integration_tests/test_live_smoke.py` leaked one ticket per live run. Its
  `test_missing_mandatory_field_raises_validation_error` asserted that a create
  with a catalog but no title is rejected "(no ticket created), so this stays
  read-only-safe by construction" — both halves false: `title` is not the
  mandatory field (the full documented body with no title creates fine), and the
  rejection does create a row. Replaced by
  `test_an_underspecified_create_body_raises_validation_error`, which omits the
  ids that really are required and reconciles the leftover ticket by its marker
  in a `finally`. Two tests added beside it: one pinning that the documented body
  lands every id, one pinning that `set_status` reaches a **non-terminal**
  status.
- `PostRequest.origin` and `PostRequest.impact_id` now accept `int | str`, but
  they were widened for different reasons, not the same one. `origin` is
  vendor-documented as a **string** (tier 1); an `int` was separately measured
  accepted on one instance (tier 4, date not recorded). `impact_id` is
  vendor-documented as an **integer** (tier 1); its `str` branch exists so a
  caller who quotes it is not rejected, not because a string was independently
  measured landing here. `origin` sends whichever type is passed, unchanged;
  `impact_id` normalizes a numeric string back to the vendor's documented int —
  see **Changed** below, where the wire-form consequences of both are set out.
- Three shipped docstrings cited a gitignored, instance-private handover note
  as the documented request body. That file is invisible to every reader of the
  published repository — a dead link — and was never the vendor documentation
  it was cited as; `docs/vendor-api-reference.md` now carries the citable
  facts instead. A new guard (`scripts/tests/test_source_citations.py`) fails
  the suite if any tracked file cites a gitignored path again — it scans
  `easyvista_python_client/**/*.py`, `scripts/**/*.py`, `docs/*.rst`,
  `docs/*.md`, `integration_tests/**/*.py`, and the root `.md` files,
  including this changelog.
- `PostRequest`'s "send the whole documented set" doctrine is corrected. The
  vendor requires only `catalog_guid` or `catalog_code`; the seven-field body
  is a hedge against per-catalog configuration measured on one instance, which
  the docstring stated as an API requirement.
- `TicketContext.to_markdown` dropped a non-default memo. Fetch was
  parameterised by `memo_fields` and rendering was not, so
  `get_ticket_context(rfc, memo_fields=("solution",))` — the headline case for
  that parameter, a deployment whose body memo is neither default — produced a
  Markdown export with no body section and no warning. It now applies the same
  role-naming rule to `memos`: when neither `description` nor `comment` has
  text, a single populated memo becomes the body under `## Description`, and
  several each get a heading derived from the field name requested.


- `ev_since_filter` / `ev_between_filter` accepted a **timestamp string with no
  UTC offset** and passed it to the wire. EasyVista accepts such a literal and
  reads it in a different zone, which moves the bound and **silently skips
  records** — measured live 2026-08-18, the same wall-clock text with and without
  its offset enumerated 13 rows and 11 rows against one instance. Both builders
  now refuse a time that carries no offset (or `Z`), matching the guard
  `format_ev_datetime` already applied to a naive `datetime`; a bare date is
  still accepted, having no time to misplace. Found by probing, not by review:
  the datetime path was guarded and the string path was not, for the identical
  hazard.
- `ev_since_filter` / `ev_between_filter` now **normalise** a timestamp string
  bound instead of passing it through. The offset gate above made an offset
  mandatory, and the obvious way to comply with a stored
  `"2026-08-17T20:26:40"` watermark is to append `+02:00` — but measured live
  2026-08-18, `LAST_UPDATE:(2025-11-28T16:14:41+01:00;)` is **HTTP 590**, as are
  minute precision, `seconds+00:00` and a space instead of `T` (which is what
  `str(aware_datetime)` produces). Only a bare date and
  millisecond-precision-with-offset (or `Z`) are honoured. An admitted string
  bound is therefore re-rendered through
  `format_ev_datetime(parse_ev_datetime(text))`, so the string and datetime
  paths now emit byte-identical bounds and both emit a rendering the wire
  accepts; a bare date is still passed through unchanged. Lowercase `z` is now
  accepted too — `parse_ev_datetime` already accepted it on the read path, so
  refusing it here rejected a value this package itself produces. The rendered
  bound is validated as well, so a `datetime` in a zone whose UTC offset is not
  a whole number of minutes (every pre-1900 `zoneinfo` entry) raises locally
  instead of emitting `+05:53:20`.
- **Documented, not changed:** the interval's lower bound is **inclusive** and
  milliseconds are honoured (verified live on three independent boundaries), so
  a watermark set to `max(t.last_update)` re-reads that boundary record on the
  next sweep. And an offset-pagination sweep over a change window must be sorted
  **descending** (`sort="LAST_UPDATE DESC"`) and de-duplicated: the rows the
  filter selects are by construction the rows that are changing, so a ticket
  touched between two pages moves within the set being paged and can slip past
  the read cursor. Descending, the row that slips is the re-touched one, whose
  stamp is now *above* the watermark, so the next sweep picks it up — the miss is
  deferred. Ascending, the row that slips is a neighbour whose stamp did *not*
  change, so it falls *below* the watermark and is lost. A caller who cannot
  tolerate even a deferred miss must page `search_tickets` with keyset
  pagination (advance the window to the last row's stamp instead of an offset),
  which `iter_tickets` cannot express. The sweep examples in `ev_since_filter`,
  the user guide and the search-syntax skill all carry the sort and the
  de-duplication. **Undocumented until now:** because descending yields the
  newest row first, the watermark reaches its final value on page 1 of any
  given sweep, so a sweep that is interrupted or capped with `max_records`
  still ends up holding the newest stamp — advancing the watermark from it
  permanently excludes every row the incomplete sweep never read. The four
  sites above now say so: advance the watermark only after a sweep runs to
  completion, and checkpoint a mid-sweep caller with keyset pagination instead.
- `Request`/`Action`/`Employee` timestamp columns now **raise** on a malformed
  value instead of falling through to pydantic's own datetime parser, which is
  far more permissive than EasyVista's format and invented plausible-looking
  instants: `"20260817"` became `1970-08-23T12:00:17Z` (56 years off) and
  `1755434441610` — what an epoch-millis format change would look like — became
  a wholly credible `2025-08-17T12:40:41.610Z`. Absorbing a format change is the
  opposite of what the guard exists for, and the docstring already promised a
  raise. The `""` unset sentinel still becomes `None`, unchanged.
- **Documentation correction:** `RequestUpdate`'s docstring claimed `DESCRIPTION`
  is empty on every ticket of the verified instance. It is not. A pooled 77-row
  sample across four orderings found `COMMENT` populated on 57 rows,
  `DESCRIPTION` on 27 and *both* on 24, with the proportions flipping by slice
  (measured 2026-08-18). The earlier 0/15 reading was a sampling artifact drawn
  from probe-authored tickets. The load-bearing claim is unchanged and still
  verified: `RequestUpdate.description` writes the `COMMENT` memo. What is
  withdrawn is the generalisation about `DESCRIPTION` being universally empty —
  which also means an instance's body memo cannot be auto-detected by sampling.
- `find_departments` and `list_actions` interpolated caller values into a `search` expression
  unescaped. Because `,` is an EasyVista combinator, a crafted value could silently widen the
  result set (verified live: a department lookup returned 2 records instead of 1). Both now
  validate the value.
- `TicketContext.to_markdown` rendered every action with an empty body. It read
  the text from `Action.comment`, but `COMMENT` is a distinct field that never
  carries it; the note supplied as `PostAction.description` comes back through
  the action's `DESCRIPTION` Memo, which is reachable only via an item-level
  `GET actions/{id}`. Verified against a live instance.
- **Every mapped exception's message no longer interpolates the raw HTTP response
  body.** For a body this client does not recognize (an nginx or WAF HTML page, a
  plain-text 503, any unmodelled shape), the message previously ended with that
  body's literal text — which then surfaced verbatim wherever the exception was
  rendered (`str(exc)`, a traceback, a test runner's failure summary), regardless
  of what the body actually contained. The message now reports only the byte
  count. **Added:** `EasyvistaError.body` (`bytes | None`) carries the raw
  response body, so the content dropped from the message is not lost — it is the
  only way left to retrieve an unrecognized body. `.status_code`, `.ev_code` and
  `.ev_message` are unaffected: a *recognized* EasyVista error body (one with a
  parseable `error`/`error_code` shape) reads exactly as it did before.
- `RECENT_TICKETS_SORT` used a colon-separated token (`RFC_NUMBER:DESC`) that
  EasyVista silently ignores, so `get_department_context(recent_tickets=...)`
  returned tickets in the API's default order rather than newest-first. The
  descending token must be space-separated (`RFC_NUMBER DESC`) — verified live
  2026-08-17 by `integration_tests/test_live_change_window.py`. Closes O-DIR-1.

### Notes

- Open item **O-590-PARTIAL**: `PUT requests/{rfc}` with `URGENCY_ID` returned
  HTTP 590 (code 2013) while nevertheless changing the stored value. A rejected
  update may therefore have partially applied — re-read before retrying. Needs a
  focused live probe (set each id from `GET /urgencies` in turn and re-read)
  before `urgency_id` can be added to `RequestUpdate`.

## [0.1.0] - 2026-07-15

Initial public release.

> **The tag is authoritative, and it disagrees with this date.** The `0.1.0` tag
> points at `3216a33` (2026-08-04), roughly 150 commits after `6df6a75`, the
> commit this section was written to describe. Per the policy above, `0.1.0`
> **is** the tree at `3216a33`; the date on this heading and the scope below
> under-describe it. The tag is published, so it is not being moved — this note
> exists so the discrepancy is recorded rather than rediscovered.

### Added

- Synchronous `EasyvistaClient` and asynchronous `AsyncEasyvistaClient` over the
  EasyVista Service Manager REST API, with Bearer or HTTP Basic authentication
  and `EasyvistaConfig.from_env()`.
- Tickets (requests): create, batch create, get, update, search, close, and
  offset-following `iter_tickets()` pagination.
- Assets, actions, and documents (base64-in-JSON upload, attachment listing).
- Departments and employees directory, including fuzzy `find_departments()`
  and department context.
- `TicketContext.get_ticket_context()` with an href-free `to_markdown()`
  renderer.
- Reporting helpers: `count_tickets`, `ticket_statistics`, and the pure
  `aggregate_tickets()` core.
- Reference normalization (`Reference`, `localized_label`) and a generic field
  model (`FieldClassification`) separating official from custom `e_*` fields.
- Typed exception hierarchy rooted at `EasyvistaError`, carrying the EasyVista
  status/error code, with non-retryable validation errors (HTTP 590, code 2013).
- `py.typed` marker — the package ships inline type information.

[Unreleased]: https://github.com/baraline/easyvista_python_client/compare/0.6.4...HEAD
[0.6.4]: https://github.com/baraline/easyvista_python_client/compare/0.6.3...0.6.4
[0.6.3]: https://github.com/baraline/easyvista_python_client/compare/0.6.2...0.6.3
[0.6.2]: https://github.com/baraline/easyvista_python_client/compare/0.6.0...0.6.2
[0.6.0]: https://github.com/baraline/easyvista_python_client/compare/0.5.0...0.6.0
[0.5.0]: https://github.com/baraline/easyvista_python_client/compare/0.4.3...0.5.0
[0.4.3]: https://github.com/baraline/easyvista_python_client/compare/0.4.2...0.4.3
[0.4.2]: https://github.com/baraline/easyvista_python_client/compare/0.4.1...0.4.2
[0.4.1]: https://github.com/baraline/easyvista_python_client/compare/0.4.0...0.4.1
[0.4.0]: https://github.com/baraline/easyvista_python_client/compare/0.3.0...0.4.0
[0.3.0]: https://github.com/baraline/easyvista_python_client/compare/0.2.0...0.3.0
[0.2.0]: https://github.com/baraline/easyvista_python_client/compare/0.1.0...0.2.0
[0.1.0]: https://github.com/baraline/easyvista_python_client/releases/tag/0.1.0
