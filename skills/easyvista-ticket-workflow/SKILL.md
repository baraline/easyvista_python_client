---
name: easyvista-ticket-workflow
description: "Create, read, search, paginate, update and close EasyVista tickets (requests) with easyvista_python_client — PostRequest, Request, RequestUpdate, create_ticket, create_tickets, get_ticket, search_tickets, iter_tickets, count_tickets, update_ticket, close_ticket, suspend_ticket, restart_ticket and requalify_ticket. Use for any ticket/incident/request operation, including discovering the instance-specific catalog codes and ids a create needs."
license: MIT
compatibility: "Requires Python 3.11+, easyvista-python-client, network access to an EasyVista Service Manager REST API, and a profile authorized for the requests resource."
metadata:
  package: easyvista-python-client
  version: "0.6.4"
---

> **Sync and async.** Examples use `EasyvistaClient`. For `AsyncEasyvistaClient`,
> use `async with`, `await` every call, and `async for` over the `iter_*`
> methods — the method names and arguments are identical. See
> `easyvista-client-setup`.

Tickets are EasyVista's `requests` resource. Reads are `get_ticket`,
`search_tickets`, `iter_tickets` and `count_tickets`; writes are
`create_ticket`, `create_tickets`, `update_ticket` and `close_ticket`.
Filtering any `search=` argument follows the grammar in
`easyvista-search-syntax` — see that skill for the rules; they are not
repeated here.

## Discover the ids first

Which fields a create actually requires is configured **per catalog, on the
EasyVista side** — the client cannot know them statically, and a missing one
comes back as `EasyvistaValidationError` (HTTP 590, code 2013). So before
writing anything: read a real ticket, and take the ids off it.

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    probe = client.search_tickets(max_rows=1)
    sample = client.get_ticket(probe.records[0].rfc_number)

    # Ids this instance actually uses, with their human labels.
    for name in ("STATUS", "DEPARTMENT", "URGENCY", "IMPACT", "CATALOG_REQUEST"):
        ref = sample.reference(name)
        print(name, "->", ref.id, ref.display)

    # Instance-specific custom columns, separated from the official ones.
    buckets = sample.classify_fields()
    print("custom:", sorted(buckets.custom))
    print("links:", sorted(buckets.links))
```

`reference(name)` resolves any reference attribute — nested object or bare
id — to a `Reference` with `.id`, `.label` and `.display` (label if present,
else id, else `None`). `classify_fields()` partitions the record into a
`FieldClassification` with `.official`, `.custom` (the instance's `e_*`
columns), `.available` and `.links` buckets. Both work on any record from any
instance with no configuration, so this pattern is how you learn what *this*
deployment needs before you build a payload for it.

## Procedure

1. Discover the ids. One call does it: `client.describe_instance()`, or
   `client.discover("CATALOG_REQUEST")` / `discover("URGENCY")` /
   `discover("IMPACT")` for one name at a time — see
   `easyvista-instance-discovery`. Never hardcode an id copied from another
   instance: catalog codes, status/urgency/impact ids and group ids are all
   instance-specific, and adjacent numbers can mean opposite things.
2. Build a `PostRequest`. The subject is the only vendor-required part, given
   either as `catalog_guid` — the vendor documents the **guid** as the
   preferred identifier — or as `catalog_code`; a body with neither is refused
   locally. Add `title`, and note that most catalogs also want `origin`,
   `department_id`, `urgency_id` and `impact_id`: that fuller body was accepted
   on every catalog tried on one instance, so it is a hedge against per-catalog
   configuration rather than an API requirement. `PostRequest` declares the rest
   of the vendor's create body too — `description`, `external_reference`,
   `severity_id`, `recipient_id` / `recipient_mail` / `recipient_name` /
   `recipient_identification`, `requestor_mail` / `requestor_name` /
   `requestor_identification`, `location_id` / `location_code`,
   `department_code`, `parentrequest`, `phone` and `submit_date` — so check the
   model before reaching for an escape hatch.
3. Put instance-specific columns in `custom_fields`; they serialize with an
   `e_` prefix unless already prefixed. For an **official** column a model does
   not declare, use `extra_payload` instead — un-prefixed, merged last (a key
   matching a declared one *ignoring case* replaces it), and not validated.
4. Call `create_ticket(ticket)`. It returns a `Request` whose `rfc_number` is
   usable immediately — see the first Gotcha for why.
5. To set body text you can read back afterwards, follow the create with
   `update_ticket(rfc, RequestUpdate(description=...))`. `RequestUpdate` also
   accepts `title`, `urgency_id`, `impact_id`, `owner_id` and
   `external_reference` (capped at 50 characters) after create — see the
   Gotchas for what it deliberately
   omits. The vendor documents no status write, and this package has none: a
   ticket's status follows its workflow. To
   complete a workflow step, end its open action with `end_action(rfc,
   action_id=..., allow_workflow_effect=WorkflowEffect.ADVANCES)` — without
   `ADVANCES`, ending a workflow step is refused (see
   `easyvista-ticket-actions`); `close_ticket` is the vendor CLOSE request and
   needs `allow_workflow_effect=WorkflowEffect.INTERRUPTS`.
6. Read one ticket with `get_ticket(rfc)`; search a page with
   `search_tickets(...)`, which returns a `SearchResult` carrying `.records`,
   `.record_count` (this page) and `.total_record_count` (every match on the
   server); walk every match with `iter_tickets(...)`, which yields `Request`
   objects directly and pages for you.
7. Close only when closing is the intent, with `close_ticket(rfc,
   allow_workflow_effect=WorkflowEffect.INTERRUPTS, status_guid=...,
   delete_actions=..., comment=...)`. The close request interrupts the
   workflow, ends (by our reading of the page) or, with `delete_actions`,
   deletes the unfinished actions, and inserts an anticipated closing action
   (vendor close page, tier 1) — documented for final statuses; nothing exempts
   the others. Then re-read the ticket: a 200 is not a receipt.

## Examples

```python
from easyvista_python_client import EasyvistaClient, PostRequest

with EasyvistaClient.from_env() as client:
    ticket = client.create_ticket(
        PostRequest(
            catalog_code="YOUR_CATALOG_CODE",
            title="Printer offline on the third floor",
            origin="Phone",  # a channel NAME, not an id -- see below
            department_id=1,
            urgency_id=1,
            impact_id=1,
            recipient_mail="user@example.com",
            custom_fields={"building": "HQ"},
        )
    )
    print(ticket.rfc_number)
```

`department_id=1`, `urgency_id=1` and `impact_id=1` above are **placeholders**
and are not guaranteed to mean anything on your instance — use the ids
`client.describe_instance()` or the discovery block printed for it.

`origin` is not an id at all: the vendor documents it as a channel **name**
(`"Phone"`, `"Email"`), which makes it the one create field with a portable,
human-readable form. An int id is also accepted (measured on one instance) and
passes through unchanged.

```python
from easyvista_python_client import EasyvistaClient, RequestUpdate

with EasyvistaClient.from_env() as client:
    updated = client.update_ticket(
        "YOUR_RFC_NUMBER",
        RequestUpdate(title="Printer offline - third floor", description="Confirmed offline at 09:15."),
    )
    print(updated.rfc_number)
```

```python
from easyvista_python_client import EasyvistaClient, RequestUpdate

with EasyvistaClient.from_env() as client:
    # impact_id, owner_id and external_reference can all be changed after
    # create, not only set at create time. external_reference is capped at
    # 50 characters -- 51 raises pydantic's own ValidationError locally,
    # before any request is sent.
    updated = client.update_ticket(
        "YOUR_RFC_NUMBER",
        RequestUpdate(impact_id=1, owner_id=1, external_reference="TICKET-REF-0001"),
    )
    print(updated.rfc_number)
```

```python
from easyvista_python_client import EasyvistaClient, ev_equals_filter

with EasyvistaClient.from_env() as client:
    search = ev_equals_filter("STATUS_ID", 3)

    page = client.search_tickets(search=search, fields=["RFC_NUMBER", "TITLE"], max_rows=50)
    print(page.record_count, "of", page.total_record_count)

    for ticket in client.iter_tickets(search=search, page_size=100, max_records=500):
        print(ticket.rfc_number, ticket.title)

    print("total matching:", client.count_tickets(search=search))
```

```python
from easyvista_python_client import EasyvistaClient, WorkflowEffect

with EasyvistaClient.from_env() as client:
    closed = client.close_ticket(
        "YOUR_RFC_NUMBER",
        # Required: the close request interrupts the ticket's workflow.
        allow_workflow_effect=WorkflowEffect.INTERRUPTS,
        status_guid="YOUR_CLOSED_STATUS_GUID",
        delete_actions=1,  # DELETES the unfinished actions
        comment="Resolved: printer power-cycled.",
    )
    print(closed.rfc_number)

    # A 200 is not a receipt on this API: re-read. end_date_ut is stamped at
    # resolution or closure, so a value here means "resolved or closed".
    print(client.get_ticket("YOUR_RFC_NUMBER").end_date_ut)
```

`allow_workflow_effect` is a required keyword of `close_ticket` (leaving it out is
a `TypeError`), and a value that does not include `WorkflowEffect.INTERRUPTS` is
refused before any request is sent (see the first Gotcha). `WorkflowEffect` and
`EasyvistaWorkflowEffectRefused` are both importable from the package root.

### Suspend and restart

`suspend_ticket` and `restart_ticket` are the vendor's suspend and restart requests
(tier 1: `rest-api-suspend-an-incident-request.md`,
`rest-api-reopen-an-incident-request.md`). Each takes an optional `comment` and an
optional `done_by_id`, and no status. They are not status setters. Both require
`allow_workflow_effect` and are refused before any request unless it includes
`WorkflowEffect.UNKNOWN`; an allowed request is sent once, never retried.

```python
from easyvista_python_client import EasyvistaClient, WorkflowEffect

with EasyvistaClient.from_env() as client:
    client.suspend_ticket(
        "YOUR_RFC_NUMBER",
        allow_workflow_effect=WorkflowEffect.UNKNOWN,
        comment="Waiting for the requester",
    )
    client.restart_ticket(
        "YOUR_RFC_NUMBER",
        allow_workflow_effect=WorkflowEffect.UNKNOWN,
        comment="Requester answered",
    )
    # Re-read: the answer carries an HREF only.
    print(client.get_ticket("YOUR_RFC_NUMBER").status_id)
```

Measured 2026-11-04 to 2026-11-10 on one instance (tier 4, may not generalise): a
suspend moves the ticket to the instance's suspended status and adds one
already-ended suspension action carrying the comment, with the workflow step left
open; a restart adds one end-of-suspension action and, in the tested case, returns
the ticket to the status it was suspended from; a restart on a ticket that is not suspended is refused with "The request is
not suspended. Operation aborted."

```python
from easyvista_python_client import EasyvistaClient, PostRequest

with EasyvistaClient.from_env() as client:
    made = client.create_tickets(
        [
            PostRequest(catalog_code="YOUR_CATALOG_CODE", title="Batch item one"),
            PostRequest(catalog_code="YOUR_CATALOG_CODE", title="Batch item two"),
        ]
    )
    print([t.rfc_number for t in made])
```

## Gotchas

- **`close_ticket` is not a status setter.** It stops the workflow. Using it to
  land an intermediate status (the package's former status setter was this same
  request) ended the ticket's initial workflow action — that is how a
  synchroniser closed tickets early. The root cause was established on
  2026-10-01/02 from the synchroniser's code (it sent the close request right
  after every create and on every status push) and from the vendor close page
  (tier 1): that page lists four processing steps, none conditional on the
  status sent — the workflow is interrupted, the status is set, the unfinished
  actions are deleted (or, by our reading, ended) and an anticipated closing
  action is inserted
  ([vendor close page](https://docs.easyvista.com/docs/rest-api-close-an-incident-request.md)).
  The drain of the open action across such a status write was measured on
  2026-09-01 on one instance (one ticket censused, target status id 24 there;
  tier 4, so it may not generalise). The page documents *final* statuses only,
  so for a non-final one it is an extrapolation the page neither exempts nor
  covers. Writes that may change the
  workflow are refused unless the call passes `allow_workflow_effect=`; the
  refusal is `EasyvistaWorkflowEffectRefused`, a `ValueError` (not an
  `EasyvistaError`), raised before any request, and an allowed workflow write is
  sent once, never retried.
- **`update_ticket` cannot set a status either, and refuses the attempt.** A
  `status_id`, `status_guid`, catalog or `parent_request_id` key smuggled in
  through `extra_payload` raises `EasyvistaWorkflowEffectRefused` unless you
  opt in with `allow_workflow_effect=`. The vendor's
  [update-an-incident-request page](https://docs.easyvista.com/docs/rest-api-update-an-incident-request.md)
  excludes `status_id`, `sd_catalog_id`, `initial_sd_catalog_id` and
  `parent_request_id` from its body outright (tier 1, read 2026-10-02), so an
  opt-in is permission to *send* it, not evidence the server will honour it;
  re-read after any such write.
- **Timestamp columns are aware `datetime`, so a record dump is not
  JSON-serialisable.** `submit_date_ut`, `creation_date_ut`,
  `max_resolution_date_ut`, `expected_date_ut`, `end_date_ut` and `last_update`
  are parsed, so `json.dumps(ticket.model_dump(by_alias=True))` and
  `json.dumps(ticket.classify_fields().official)` raise `TypeError`. For a dump,
  use `model_dump(mode="json")`. `classify_fields()` takes **no arguments**, so
  that keyword has nowhere to go there: render the values with
  `format_ev_datetime` before serialising the bucket, or re-key a JSON-mode dump
  by the bucket's keys — `dumped = ticket.model_dump(mode="json",
  by_alias=True)`, then `{k: dumped[k] for k in ticket.classify_fields().official}`.
  Only the
  **declared** columns are parsed — an instance-specific date reached through
  `classify_fields().custom` is still the raw string, so pass it through
  `parse_ev_datetime` before comparing the two. No write model accepts a
  `datetime`, `custom_fields` included: a `datetime` there fails inside the HTTP
  layer with a bare `TypeError`, so render it yourself.
- `create_ticket`'s response body is **HREF-only** — the API returns no
  `RFC_NUMBER`. `Request` derives `rfc_number` from the trailing path segment
  of the `href` (its own model validator does this, and it is checked against
  a live create response, not just a synthetic one), so `ticket.rfc_number`
  works right after a create; nothing else on the returned `Request` is
  populated. Re-read with `get_ticket(ticket.rfc_number)` if you need the
  full record.
- `RequestUpdate(description=...)` writes the ticket's **COMMENT** memo, not
  `DESCRIPTION` — on the instance this client was verified against,
  `DESCRIPTION` stayed empty and `COMMENT` carried the text. Which one a given
  deployment actually populates is a per-instance configuration choice. Read
  it back with `resolve_memo("requests/{rfc}/comment")`, or take
  `TicketContext.comment`, which resolves it for you.
- **A memo stores exactly what you send, and nothing renders Markdown for
  you.** Measured 2026-09-30 on one instance (tier 4, may not generalise): a
  ticket memo written through the API with HTML was stored byte for byte, and
  the web UI rendered its `<p>` elements as paragraphs. So what `resolve_memo`
  returns is whatever was written -- HTML, plain text, or Markdown nobody
  rendered -- and Markdown you write is stored as Markdown. The optional `content`
  extra (`pip install "easyvista-python-client[content]"`) converts both ways:
  `EasyvistaContentConverter.to_transport(markdown)` before the write,
  `EasyvistaContentConverter.from_transport(memo)` on what `resolve_memo`
  returns. It lives in the `easyvista_python_client.content` subpackage, not
  the package root, so it is not imported unless you ask for it. Its Markdown
  is **CommonMark with GFM tables**, rendered by cmark-gfm: a newline is a
  line break, raw HTML passes through, and no other GFM extension is on, so
  `~~strike~~` stays literal (write `<s>...</s>`). Reading spells a memo's
  text as literal text -- a typed `__init__` comes back as `\_\_init\_\_`,
  `# titre` at a line start as `\# titre`, `<Entrée>` as `\<Entrée>` -- so
  render the Markdown to display it rather than stripping the backslashes.
  A memo with no HTML element reads as literal lines; pass
  `plain_text_is_markdown=True` when the value is your own Markdown. Write a
  memo as HTML or as Markdown, not both: one real HTML element makes the
  whole value HTML. A nested table comes back as its words, and a table
  without a header row gains an empty one. It sanitises nothing: raw HTML,
  `javascript:` link targets and `<javascript:...>` autolinks in the Markdown
  go out live, so neutralise them in Markdown you did not write.
- A `description` passed to **`PostRequest`** at create time was not readable
  back through either memo on the verified instance. Follow the create with
  an `update_ticket` when the body must be retrievable.
- `create_tickets` sends **one POST per ticket, sequentially, on both
  surfaces** — EasyVista creates only the first item of a multi-item body. A
  failure at item *k* means items 0..k-1 exist and the rest do not. It is
  deliberately not a fan-out.
- `Request.title` is legitimately `None` for tickets created through the
  portal/catalog on some instances; the human summary lives in the
  description or the catalog path instead.
- Write models reject unknown fields (`extra="forbid"`), so a typo raises
  locally rather than being silently dropped by the API.
- Mandatory fields are per-catalog. HTTP 590 with code 2013 means a missing
  mandatory field or an invalid catalog reference — it is **not** retried,
  because it is deterministic.
- The project's own content-fidelity probe script
  (`scripts/validate_live_content_fidelity.py`) keeps its create payload to
  plain ASCII, avoiding `--`, `[`, `]`, `/` and `.`, as a **precaution**
  against a server-side content rejection (HTTP 590) — its own comment
  reasons that the create call "is not wrapped, so a server-side content
  rejection (HTTP 590) here would abort the whole run." No tracked test has
  actually observed such a rejection, so treat this as a precaution worth
  copying, not a documented rule: if a create 590s and every id above checks
  out, stripping punctuation from the title/description before concluding
  the catalog is misconfigured is a reasonable next thing to try.
- The accepted **write** format for the date fields is unverified; both a
  string and an int probe returned 590. Do not attempt to set them.
- `RequestUpdate` deliberately does **not** expose `severity_id` (`SEVERITY_ID`
  is rejected with HTTP 590) or a priority field (EasyVista derives priority
  from urgency x impact rather than exposing a writable column).
- `RequestUpdate(urgency_id=...)` needs an id from the ticket type's own
  urgencies. An id the table does not hold is refused with HTTP 590. An id of
  another type's urgencies can be stored anyway: an incident given a request's
  id answered 590 *and* stored it. Re-read the ticket after a 590 before
  retrying.

### Requalify

`requalify_ticket` sends a `requalified` body naming exactly one target catalog:
`catalog_id`, `catalog_code` or `catalog_guid` (zero or several raise `ValueError`
before any request). The vendor says a requalification starts a new workflow (tier 1:
`action.md`), so it requires `allow_workflow_effect` and is refused unless it
includes `WorkflowEffect.UNKNOWN`; an allowed request is sent once, never retried.

```python
from easyvista_python_client import EasyvistaClient, WorkflowEffect

with EasyvistaClient.from_env() as client:
    client.requalify_ticket(
        "YOUR_RFC_NUMBER",
        allow_workflow_effect=WorkflowEffect.UNKNOWN,
        catalog_code="YOUR_CATALOG_CODE",
    )
    # The answer is not a receipt: re-read to confirm the landing.
    print(client.get_ticket("YOUR_RFC_NUMBER").sd_catalog_id)
```

Measured on one instance on 2026-11-16 (tier 4, may not generalise): an incident
lands even when the server answers HTTP 590; a request is refused with 400 and code
2117; a request sent to an incident catalog entry is refused with 400 and code 2119.
