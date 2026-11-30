---
name: easyvista-ticket-actions
description: "Read and write the action log on an EasyVista ticket with easyvista_python_client — create_task and PostTask (the one call that posts a COMMENT: a task is an action born already ended, so its text shows in the history), plus create_action, end_action (an action is born OPEN and its text does not show until ended), list_actions, iter_actions, get_action, update_action and reassign_action (hand an action, such as the open workflow step, to another group or person without ending it) with PostAction, Action and ActionUpdate. Covers why there is no private-comment flag and that visibility is the action TYPE instead, how to recover a created action's id, how to page a whole log past the one-page cap, and how to resolve an action's note text, which the list endpoint does not return. Use for ticket comments, followups, work notes, internal or private comments, progress entries or any per-ticket action history, and to reassign, escalate or transfer an action."
license: MIT
compatibility: "Requires Python 3.11+, easyvista-python-client, network access to an EasyVista Service Manager REST API, and a profile authorized for the actions sub-resource."
metadata:
  package: easyvista-python-client
  version: "0.6.3"
---

> **Sync and async.** Examples use `EasyvistaClient`. For `AsyncEasyvistaClient`,
> use `async with`, `await` every call, and `async for` over the `iter_*`
> methods — the method names and arguments are identical. See
> `easyvista-client-setup`.

Actions are EasyVista's per-ticket work log — the closest equivalent to a
followup. Eight methods: `create_task(rfc, task)`, `create_action(rfc, action)`,
`list_actions(rfc)`, `iter_actions(rfc)`, `get_action(action_id)`,
`update_action(action_id, update)`, `reassign_action(action_id, group_id=...)`
and `end_action(rfc, action_id=...)`. The list and item shapes differ
substantially, which is where most mistakes come from.

## Two shapes of the same record

- `list_actions(rfc)` returns a **slim collection record**: by default it
  carries `ACTION_ID`, `ACTION_LABEL_FR`, `ACTION_NUMBER`, `DONE_BY_ID` and
  `EXPECTED_START_DATE_UT`, but **not** the note text, and not
  `CREATION_DATE_UT`/`LAST_UPDATE` either. (Which language column the default
  projection returns was measured on one French instance and may differ on
  yours.)
- **Read `action.label`, never `action.action_label_fr`.** `label` is a
  property that scans every `ACTION_LABEL_<lang>` column in
  `DEFAULT_LANGUAGE_ORDER` and skips untranslated `[placeholder]` values. On a
  single-language instance the *other* language columns echo the primary text
  wrapped in brackets, so on an English deployment `action_label_fr` is
  `"[Customer Comment]"` — not `None` — and reading it directly yields the
  placeholder. Being a property, it is not a serialized field: it never appears
  in `model_dump()` or `classify_fields()`. For a different language order call
  `localized_label(action.model_dump(by_alias=True), "ACTION_LABEL",
  languages=("_GE",))`.
- Pass `fields=` to widen that projection in one request instead of an item
  fetch per action: `list_actions(rfc, fields=["ACTION_ID",
  "ACTION_TYPE_ID", "CREATION_DATE_UT", "LAST_UPDATE", "DONE_BY_ID"])`
  returns those columns top-level on every row. The note text stays
  unreachable this way — `DESCRIPTION`/`COMMENT` are Memo sub-resources and
  come back as HREF objects under any projection — and `fields="*"` is
  **not** a wildcard, it silently reduces to `ACTION_ID` alone.
- `iter_actions(rfc)` is `list_actions` with paging: same records, same
  `fields=` projection, but it follows `@next` until the server runs out
  instead of stopping at one page. Use it whenever a ticket's **complete** log
  matters; see the pagination gotcha below.
- `get_action(action_id)` returns a **fuller item record** whose `DESCRIPTION`
  and `COMMENT` are memo href objects — that is, `action.description` is a
  `dict` with an `HREF`, not a string, until something resolves it.
- The note text supplied as `PostAction.description` comes back through
  **`DESCRIPTION`**, not `COMMENT`.
- The simplest way to get resolved bodies is `client.get_ticket_context(rfc)`,
  which fetches each action item-level and resolves its memo for you — see
  `easyvista-reporting-and-context`.

## Two stored text fields, but only ONE is displayed

**An action stores two text fields**, `description` and `comment`, each
addressable afterwards as its own memo (`actions/{id}/description`,
`actions/{id}/comment`). `PostAction` writes both, and both persist from a
single create — verified live 2026-08-28: each read back with exactly the text
sent. The instance's own OpenAPI declares both on the create body and its
example populates both.

**They are independent in storage, not in visibility.** The UI shows **one**
text field per action, under a header reading literally *"comment or
description"*: it renders `DESCRIPTION` when that memo has text, and falls back
to `COMMENT` only when it is empty. So **`description` shadows `comment`**
(measured in the UI 2026-09-01 on one instance, Service Manager 2025.3 — one
instance, one date, may not generalise).

A `comment` written beside a populated `description` is stored, reads back
cleanly through the API, and is **never shown to anyone**. There is no error and
no dropped field, so nothing signals the loss. `comment` is not a private
channel — it is the unread one.

```python
# `description` is the field the history renders. Anything a person must read
# goes here.
PostAction(
    action_type_id=YOUR_TYPE_ID,
    group_id=YOUR_GROUP_ID,
    description="The text a reader will actually see.",
    # `comment` is a second memo on the same record. Set it only when you are
    # deliberately leaving `description` empty, or when you mean it as
    # API-only metadata -- with a description present, nobody reads it.
)
```

To make text private, use the action **type** (see below) — that is the only
distinction the API carries.

## To post a comment, create a TASK — not an action

**This is the single most important thing in this skill.** A task and an action
are the same underlying record; they differ in the state they are born in, and
that decides whether anyone ever sees the text.

| | `create_action` | `create_task` |
|---|---|---|
| endpoint | `POST requests/{rfc}/actions` | `POST requests/{rfc}/tasks` |
| body | wrapped | **flat** at the root |
| born | **open** — work still to do | **ended** — work reported |
| in the UI | pending row, text **not** shown | history entry **with** its `description` |
| needs ending | yes | no |
| `parent_action_id` | needed when the ticket has 2+ open actions | not needed |
| parent-resolved | **yes** — needs exactly one open action, or an explicit parent | no |
| use for | work someone must still do | **comments** |

```python
from easyvista_python_client import PostTask

client.create_task(
    "YOUR_RFC_NUMBER",
    PostTask(
        action_type_id=YOUR_INTERNAL_TYPE_ID,
        group_id=YOUR_GROUP_ID,
        description="Internal working note.",
    ),
)
```

Verified live 2026-08-28: tasks came back with `END_DATE_UT` and
`STATUS_ID_ON_TERMINATE` already set, and their text appeared in the history.
`action_type_id` and one of `group_id` / `group_name` / `group_mail` are
mandatory; `PostTask` refuses a body missing either rather than letting the
server answer with a 590 that names no field.

**A task is write-only as a resource.** `POST requests/{rfc}/tasks` is the only
verb the route has, and the API declares **no task read route at all** (tier 2,
read 2026-09-02 on two 2025.3 deployments). So `create_task` returns an
`Action`, there is no `Task` read model and no `list_tasks` — a task is written
as a task and read back through `list_actions` like any other row. A GET against
the tasks path answers 403, which on this API proves nothing either way.

**No action-record column observed so far says which route created it**, so do
not try to reconstruct the distinction on the read side. In particular the effort
columns do not: measured over 1500 live rows 2026-09-02, 39 of 49
`Commentaire [Public]` comments carried a non-empty `ELAPSED_TIME` (one with
`TIME_COST='99,00'`), while 173 workflow rows carried an empty one. To pick
conversation out of a timeline, filter on an `action_type_id` allowlist your
administrator confirms, and use `action.is_workflow_generated` to drop the
workflow engine's own rows.

**`is_workflow_generated` needs `WORKFLOW_ID` projected, or it is always
`False`.** It reads that one column, and the column is NOT on the default
`list_actions` projection — so on default rows the filter silently drops nothing
and every workflow row survives. The same applies to all five effort columns:
unprojected they read `None`, which is indistinguishable from the `''` that means
"does not apply". Ask for them:

```python
actions = client.iter_actions(
    "YOUR_RFC_NUMBER",
    fields=[
        "ACTION_ID", "ACTION_TYPE_ID", "WORKFLOW_ID",
        "ELAPSED_TIME", "START_DATE_UT", "END_DATE_UT",
    ],
)
conversation = [
    a for a in actions
    if not a.is_workflow_generated and a.action_type_id in YOUR_COMMENT_TYPE_IDS
]
```

**If a caller creates an action and stops**, nothing is lost — the text is
stored — but the row renders without it until the action is ended. Use
**`end_action`**, which wraps the vendor's `PUT actions/{rfc_number}` /
`end_action` route —
[docs](https://docs.easyvista.com/docs/rest-api-finish-an-action-attached-to-an-incident-request.md).

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    client.end_action(
        "YOUR_RFC_NUMBER",
        action_id=YOUR_ACTION_ID,
        # Your instance's own date spelling, not ISO 8601.
        start_date="01/09/2026 17:00:00",
        end_date="01/09/2026 17:15:00",
        elapsed_time=15,  # MINUTES
    )
    # A 200 is not a receipt on this API, and the response is href-only.
    print(client.get_action(YOUR_ACTION_ID).model_dump(by_alias=True)["END_DATE_UT"])
```

> **Ending a workflow action advances the workflow.** Measured 2026-09-01 on
> one instance (2/2 tickets): ending a fresh ticket's open type-20 *Traitement
> Operation* action moved the **ticket** from *En cours* to *Résolu* and
> spawned a new open type-1 *Validation Self Service* action. A control the
> same day showed ending a type-94 action the caller had created left both the
> status and the action count untouched. So ending your own action is inert;
> ending a workflow step is a state change on the ticket.
>
> **`end_action` therefore guards it.** It makes one read first (an item read
> projecting `ACTION_ID` and `WORKFLOW_ID`) and refuses a workflow step
> (`WORKFLOW_ID` set), a record that comes back without `WORKFLOW_ID`, or a
> record whose `ACTION_ID` is not the one you asked for, unless you pass
> `allow_workflow_effect=WorkflowEffect.ADVANCES`. If that read fails, its error
> propagates and the end request is not sent; a 403 there says nothing about
> whether ending is permitted. Ending your own action needs no opt-in; whether
> an action created under the step carries a `WORKFLOW_ID` is unmeasured — if it
> does, the end is refused, and you opt in. `WORKFLOW_ID` is what separates the
> engine's rows from a caller's (tier 4: 1500 of 1500 rows, 2026-09-02, one
> instance, so it may not generalise). The refusal is
> `EasyvistaWorkflowEffectRefused`, a `ValueError` (not an `EasyvistaError`),
> raised before the end request; an allowed end is sent once, never retried.
> `action_id` must be a positive integer.
>
> **`end_all=True` ends every open action, the workflow step included; it needs
> `WorkflowEffect.ADVANCES`.** Omitting `action_id` is not that form: a bare
> `action_id=None` is refused, because `Action.action_id` is legitimately `None`
> on a create response or a projection without `ACTION_ID`.

To end a workflow step on purpose, say so at the call site:

```python
from easyvista_python_client import EasyvistaClient, WorkflowEffect

with EasyvistaClient.from_env() as client:
    client.end_action(
        "YOUR_RFC_NUMBER",
        action_id=YOUR_WORKFLOW_STEP_ACTION_ID,
        # The workflow moves on to its next step. Status ids are per instance,
        # so read the ticket back rather than assuming where it landed.
        allow_workflow_effect=WorkflowEffect.ADVANCES,
    )
    print(client.get_ticket("YOUR_RFC_NUMBER").reference("STATUS").display)
```

> **Retraction (2026-09-01).** An earlier revision of this skill said every
> documented form returned `590 Action not found` and called that an
> instance/profile restriction to raise with an administrator. **That was
> wrong.** The 590 comes from replaying the call against an action that is
> *already ended* — the message means "no OPEN action matched", not "you may
> not do this". Do not raise it with your administrator.

Details, all measured 2026-09-01 on one instance (Service Manager 2025.3 — one
instance, one date, may not generalise):

- `end_date` takes `dd/mm/yyyy hh:mm:ss` (also `hh:mm`; a bare date lands at
  midnight). **ISO 8601 is rejected** with `590 "Invalid End Date"`.
- `elapsed_time` is in **minutes**.
- Send `start_date` explicitly. Left to derive it, the server returns
  `START_DATE_UT` early by the instance's UTC offset — confirmed with a
  DST control, so it is the offset and not a fixed constant. An explicit
  `start_date` is stored faithfully.
- The path segment is the **RFC number**, not an action id, despite the route
  living under `/actions`; `PUT actions/{action_id}` answers 404 even with the
  id also in the body.

For comments none of this arises, because a task is born ended.

## Visibility is by action TYPE, and the labels say which

There is no per-action visibility flag — 88 item-level columns, no
public/private boolean. The distinction lives in the **type**. On the verified
instance: **94** = `Commentaire [Public]` / `Customer Comment`, **95** =
`Note Interne [Privé]` / `Internal Note`.

**There is no reference table, and the ids are still discoverable.** Both
halves matter:

- The instance's own OpenAPI declares **no `action-types` route at all** (read
  from `GET {api_root}/swagger`, 2026-08-27, EasyVista 2025.3). `GET
  action-types` answers 403, but on this API a forbidden path and an unknown
  one both answer 403, so that response never told you which it was. There is
  nothing to enumerate and nothing for an administrator to unblock here.
- Every action record nevertheless carries its own `ACTION_TYPE_ID` beside
  translated `ACTION_LABEL_*` columns, so the types an instance actually uses
  are recoverable from the data — `client.discover("ACTION_TYPE")` does exactly
  that sampling for you (see `easyvista-instance-discovery`).

Two bracket conventions appear in `ACTION_LABEL_*` and they mean **opposite**
things:

| In `ACTION_LABEL_*` | Means | Example |
|---|---|---|
| whole label wrapped in brackets, echoing another language | untranslated placeholder, no meaning — `localized_label` discards it | `EN='[Analyse et résolution]'` on a French instance |
| bracketed **suffix** on distinct text, with real sibling translations | a genuine marker written by whoever configured the instance | `FR='Commentaire [Public]'` beside `EN='Customer Comment'` |

The test is whether the siblings are real translations or brackets — not
whether brackets are present. An earlier revision of this package conflated
the two and deleted the true finding. Do not read every `[...]` as noise, and
do not read one as "restricted" either: a marker is a convention on one
deployment, not an API feature. Nothing on an action record states what its
type *means*, so confirm the mapping with whoever administers the instance
before relying on it for anything that must not leak.

The honest answer to "how do I post an internal note?" is: **ask the EasyVista
administrator which action type id to use**, pin it in configuration, and pass
it.

```python
from easyvista_python_client import EasyvistaClient, PostAction

# Read off YOUR instance with the block above and confirmed with its
# administrator. 94/95 are what the verified instance uses; not portable.
INTERNAL_NOTE_TYPE_ID = 95
YOUR_GROUP_ID = 3

with EasyvistaClient.from_env() as client:
    client.create_action(
        "YOUR_RFC_NUMBER",
        PostAction(
            action_type_id=INTERNAL_NOTE_TYPE_ID,
            group_id=YOUR_GROUP_ID,
            description="Internal: credentials rotated.",
        ),
    )
```

To reconcile what the administrator says against the data, list the types a
ticket already uses. Most will be workflow-generated steps, not human notes —
those carry an empty `DONE_BY_ID`.

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    for action in client.iter_actions("YOUR_RFC_NUMBER"):
        action_type = action.reference("ACTION_TYPE")
        print(action_type.id, action_type.display, action.done_by_id)
```

## Editing an action

`update_action(action_id, ActionUpdate(description=...))` edits an existing
action's note — **including one that has already been ended**, where the new
text replaces what the history shows (measured 2026-09-01, one instance). That
is how to correct or extend a note visibly after the fact.

**Write `description`, not `comment`.** `ActionUpdate` exposes both, but
`description` shadows `comment` in the UI (see above), so an
`ActionUpdate(comment=...)` on an action that already has a description returns
200, re-reads cleanly through the API, and changes nothing a person sees.

Two asymmetries worth knowing:

- Unlike `create_action`/`list_actions`, which are ticket-scoped
  (`rfc_number`), `update_action` is keyed on the **action id alone** — it
  calls the top-level `PUT actions/{id}`. That is not a permission quirk: no
  `requests/{rfc}/actions/{id}` route exists on this API at all.
  `POST requests/{rfc}/actions` is create-only; the list, item and update
  operations live on `/actions` and `/actions/{id}`. A 403 here would not have
  told you which, because this API answers 403 for an unknown path as well as
  for a denied one.
- An action can be **edited but not deleted**: this API declares only GET, PUT
  and PATCH on `actions/{id}` — there is no DELETE verb — so there is
  deliberately no `delete_action`.

## Reassign an action

`reassign_action(action_id, group_id=..., done_by_id=...)` hands an action to
another group and/or person without ending it — the way to escalate the open
workflow step. At least one id is required; both are positive integers, and both
are per-deployment, so look them up (next section) rather than hardcoding them. A
group id is the one that may not be readable: on the measured instance
(2026-10-02, one instance) `GET groups` answered 403, which this API also answers
for an absent route, so if yours does too, take the group id from your
administrator or from a record that already carries one. `done_by_id` is an
employee id: find one with `search_employees` or `get_employee`.

`clear_done_by=True` empties the action's person instead, so that a step moved to
another group does not keep the person of the group it left:
`reassign_action(step.action_id, group_id=..., clear_done_by=True)` does both in
one write. It cannot be combined with `done_by_id`. Measured 2026-11-30 on one
instance (two tickets, may not generalise): `null` and `""` are refused with HTTP
590, and an integer is stored as sent without any check that it names an employee,
so the clear sends `0`. The action then reads `DONE_BY_ID` 0, not empty, and the
ticket's `OWNER_ID` followed to 0 within 150 s.

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    actions = client.iter_actions(
        "YOUR_RFC_NUMBER",
        fields=["ACTION_ID", "WORKFLOW_ID", "GROUP_ID", "END_DATE_UT"],
    )
    # The open workflow step: WORKFLOW_ID set, no end date yet.
    step = next(a for a in actions if a.is_workflow_generated and not a.end_date_ut)
    client.reassign_action(step.action_id, group_id=YOUR_OTHER_GROUP_ID)
    # Re-read: this API answers 200 while dropping a field it did not store.
    print(client.get_action(step.action_id).group_id)
```

The vendor documents no REST reassignment route (tier 1,
`rest-api-update-an-action.md` lists no group column among its exclusions, and the
UI's transfer is a wizard), so the effect is measured, not specified. Measured
2026-10-02 on one instance (Service Manager 2025.3; two tickets, so it may not
generalise): the group was stored (`GROUP_ID` 57 to 50 on the open workflow step
of both tickets); the step stayed open and the ticket's status did not move; the
open actions were unchanged and no new action rows appeared. The ticket's own
`OWNING_GROUP_ID` was read on one ticket only and had not moved; that reading was
taken too soon. Measured 2026-11-04 to 2026-11-10 on one instance (several tickets,
may not generalise): **the ticket's `OWNING_GROUP_ID` follows the step's new group**
after a delay of a few seconds to about two minutes (consistent with a server-side
job; inferred, not observed; `LAST_UPDATE` moves with it); the status does not move,
the step is not started and no action row is added. Also measured 2026-11-04 on one
ticket: after `done_by_id` was written on the step, the ticket's `OWNER_ID` followed
about 1 min 45 s later. The person's effect on the step was not measured beyond that
one `OWNER_ID` observation, and whether the UI wizard's notifications fire is not
observable from the API.
`reassign_action` is not refused by the workflow guard, because the group and the
person are data the workflow reads, not workflow state.

## Discover the ids first

`action_type_id` and `group_id` are instance-specific. One call finds both —
see `easyvista-instance-discovery`:

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    for found in client.discover("ACTION_TYPE"):
        print(found.id, found.label, found.count)
    for group in client.discover("GROUP"):
        print(group.id, group.label)
```

Sampling by hand is the same thing spelled out. Most rows are
workflow-generated steps rather than human notes — those carry an empty
`DONE_BY_ID`:

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    for action in client.iter_actions("YOUR_RFC_NUMBER"):
        print(action.action_id, action.action_type_id, action.label,
              action.done_by_id)
```

The **ids** are discoverable either way. Which one means "internal note" and
which means "customer comment" is a label a human still has to read: confirm it
with the EasyVista administrator, then pin the ids in your own configuration.

## Procedure

1. Discover the instance's action type ids and group ids, with their labels
   (see "Discover the ids first" above). Which id means "internal" is a
   per-deployment configuration choice: confirm it with the EasyVista
   administrator, then pin it in your own configuration.
2. Decide what the record IS, because it decides the call:
   - **a comment** — something to be read — go to 3a;
   - **work someone must still do** — go to 3b.
3. a. `create_task(rfc, PostTask(action_type_id=..., group_id=..., description=...))`.
      This is the default and covers every comment, note and progress update.
      A task is the same record as an action but born **ended**, so its text
      appears in the ticket history immediately. `action_type_id` (or
      `action_type_name`) and one of `group_id` / `group_name` / `group_mail`
      are mandatory; `PostTask` refuses a body missing either locally, rather
      than letting the server answer with a 590 that names no field.

   b. `create_action(rfc, PostAction(action_type_id=..., group_id=..., description=...))`.
      Use it **only** for work still to be done. The action is created *open*,
      and an open action renders in the UI as a pending row with its text NOT
      shown, which reads as though the note was lost. Finish it with
      `end_action(rfc, action_id=...)` (see the section above for the fields
      and for what ending a *workflow* action does to the ticket).
      `end_action` reads the action first and refuses a workflow step
      (`WORKFLOW_ID` set) or a record without `WORKFLOW_ID` unless you pass
      `allow_workflow_effect=WorkflowEffect.ADVANCES`; ending your own action
      needs no opt-in, but whether an action created under a step carries a
      `WORKFLOW_ID` is unmeasured — if it does, the end is refused, and you opt
      in. Note the create route is parent-resolved: it needs exactly one open
      action on the ticket, or an explicit `parent_action_id` naming an open one.
4. To address the action or task you just created, diff `list_actions` across
   the call — the create response cannot give you the id (see Gotchas).
5. To read note text, either call `get_action` and resolve the memo href with
   `resolve_memo`, or take `get_ticket_context(rfc)` and read
   `context.actions`.
6. To edit a note afterwards, call `update_action(action_id,
   ActionUpdate(description=...))` — by the action id alone, not the ticket.

## Examples

Posting a comment — the common case, and a **task**, not an action:

```python
from easyvista_python_client import EasyvistaClient, PostTask

with EasyvistaClient.from_env() as client:
    client.create_task(
        "YOUR_RFC_NUMBER",
        PostTask(
            action_type_id=94,
            group_id=1,
            description="Called the user back; printer power-cycled.",
        ),
    )
```

Only when the work is genuinely still to be done, an **action** instead. It is
born open, so its text does not render in the history until it is ended —
finish it with `end_action` (above) once the work is done; that needs no opt-in
for an action you created, subject to the `WORKFLOW_ID` caveat above:

```python
from easyvista_python_client import EasyvistaClient, PostAction

with EasyvistaClient.from_env() as client:
    action = client.create_action(
        "YOUR_RFC_NUMBER",
        PostAction(
            action_type_id=94,
            group_id=1,
            description="Chase the supplier for a replacement drum.",
        ),
    )
    print(action.href)
```

`action_type_id=94` and `group_id=1` above are placeholders — 94 is the
public-comment type on one measured instance, where type 1 is a workflow step
type (measured 2026-09-01, one instance; it may not generalise). Read your own
with `client.discover("ACTION_TYPE")` and `client.discover("GROUP")`.

```python
from easyvista_python_client import EasyvistaClient, PostAction

with EasyvistaClient.from_env() as client:
    rfc = "YOUR_RFC_NUMBER"

    # The create response carries no ACTION_ID, so diff the list around it.
    before = {a.action_id for a in client.list_actions(rfc)}
    client.create_action(
        rfc, PostAction(action_type_id=94, group_id=1, description="Triaged.")
    )
    after = client.list_actions(rfc)
    created = [a for a in after if a.action_id not in before]
    print([a.action_id for a in created])
```

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    action = client.get_action(12345)

    # On the item-level record the note is a memo href, not a string.
    body = action.description
    if isinstance(body, dict) and body.get("HREF"):
        body = client.resolve_memo(body["HREF"])
    print(body)
```

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    context = client.get_ticket_context("YOUR_RFC_NUMBER")
    for action in context.actions:
        print(action.action_id, action.description)
```

```python
from easyvista_python_client import ActionUpdate, EasyvistaClient

with EasyvistaClient.from_env() as client:
    # Keyed on the action id alone -- NOT the ticket's rfc_number.
    client.update_action(
        12345, ActionUpdate(description="Corrected: printer power-cycled twice.")
    )
    # The PUT's own response body has never been captured, so do not read the
    # returned Action's fields -- re-read instead.
    print(client.get_action(12345).description)
```

```python
from easyvista_python_client import EasyvistaClient

with EasyvistaClient.from_env() as client:
    # Project timestamps and author onto the list in one request instead of
    # an item fetch per action.
    actions = client.list_actions(
        "YOUR_RFC_NUMBER",
        fields=["ACTION_ID", "ACTION_TYPE_ID", "CREATION_DATE_UT", "DONE_BY_ID"],
    )
    for action in actions:
        print(action.action_id, action.created_at, action.done_by_id)
```

## Gotchas

- **`PostAction` requires an action type and a group.** Tier 1 lists both as
  required on the create-an-action route, so a body missing either is refused
  at construction rather than drawing an HTTP 590 that names no field. Name the
  type with `action_type_id` (preferred), `action_type_name` or
  `action_type_guid`, and the group with `group_id`, `group_name` or
  `group_mail` — any one of each is enough, and a field passed through
  `extra_payload` counts. `PostTask` has always enforced the same rule on the
  same vendor sentence. `parent_action_id` is also available, for an action of
  a child type hanging off its parent.
- **`create_action` gives you no usable id.** The live create response is an
  HREF naming the **parent request**, with no `ACTION_ID`. The model's
  href-derivation deliberately declines to fire (the tail is an RFC number,
  not a numeric id) rather than inventing one. Diff `list_actions` across the
  call. `integration_tests/test_live_ticket_history.py` shows the pattern.
- `list_actions` does not return note text. A rendering built from the list
  alone has empty bodies.
- `action.description` and `action.comment` are `str | dict | None`. Check
  the type before treating either as text.
- **A non-empty `description` hides `comment` from the UI.** The history shows
  one text field per action — `DESCRIPTION`, falling back to `COMMENT` only
  when `DESCRIPTION` is empty (measured 2026-09-01, one instance, 2025.3). So a
  resolution written to `comment` beside a populated `description` is stored,
  API-readable and unread. To reproduce what a person saw, take
  `description or comment` — which is what `get_ticket_context` and
  `TicketContext.to_markdown` now do, resolving the `COMMENT` memo only when
  `DESCRIPTION` comes back empty.
- **Note text is stored as sent, and nothing renders Markdown for you.** A
  memo holds what it was written with -- HTML written through the API was
  stored byte for byte (measured 2026-09-30 on a ticket memo, one instance,
  tier 4, may not generalise) -- so a resolved note may be HTML, and Markdown
  written as-is is stored as-is. The optional `content`
  extra (`pip install "easyvista-python-client[content]"`) converts both ways:
  `EasyvistaContentConverter.to_transport(markdown)` for the `description` you
  write, `EasyvistaContentConverter.from_transport(memo)` on what
  `resolve_memo` returns. Import it from the `easyvista_python_client.content`
  subpackage. Its Markdown is **CommonMark with GFM tables**: a newline you
  write is a line break, but `~~strike~~`, bare `www.` links and `- [ ]` task
  boxes are not extensions it enables, so write `<s>...</s>` and
  `<https://...>` instead. An unescaped `__init__` you write renders as a bold
  `init`. Reading spells a note's text as literal text (`__init__` comes back
  as `\_\_init\_\_`, a displayed `<b>` as `\<b>`), so render the Markdown
  rather than stripping its backslashes. Underline and strike come back as raw
  `<u>` and `<s>` tags (a `<u>` round a block is dropped and the block kept),
  and a note with no HTML in it reads as literal lines.
  It sanitises nothing: raw HTML, `javascript:` link targets and
  `<javascript:...>` autolinks go out live, and reading keeps a memo's
  `javascript:` links, so neutralise both in Markdown you did not write — a
  comment sync relaying another ITSM's text is exactly that case. See
  `docs/content.rst` for what survives a round trip.
- **`create_action` resolves an implicit parent** and needs exactly **one** open
  action on the ticket: zero gives `590 "Parent action not found or incorrect"`,
  two or more gives `590 "Ambiguous query : many parent actions found"`, and an
  explicit `parent_action_id` naming an **open** action succeeds either way (an
  ended one is refused). A fresh ticket carries exactly one open workflow action,
  and a close request drains the open set to zero (the vendor close page says
  the unfinished actions are deleted, or by our reading ended — tier 1; one
  ticket was censused on 2026-09-01 on one instance — tier 4, so it may not
  generalise) — so in practice a bare `create_action` works only on a ticket
  nobody has moved yet. `create_task` is not parent-resolved and is unaffected.
- **The workflow guard covers the other action writes too.** `create_action`,
  `create_task` and `update_action` refuse a body whose `extra_payload` ties the
  record into the workflow — `WORKFLOW_ID`, `STAGE_ID`, `PROCESS_STEP_ID` or
  `STATUS_ID_ON_TERMINATE`; on an action also an end date (a task is born ended,
  so its end date is ordinary); on an update also a type, a parent or a ticket
  link; on a task also `PARENT_ACTION_ID` — with
  `EasyvistaWorkflowEffectRefused`, before any request, unless the call passes
  `allow_workflow_effect=`. The fields `PostAction`, `PostTask` and
  `ActionUpdate` declare need no opt-in. That is a deny-list of columns, and one
  cannot be complete: the vendor's
  [update-an-action page](https://docs.easyvista.com/docs/rest-api-update-an-action.md)
  accepts "all the fields from the AM_ACTION table except those mentioned below"
  (tier 1, read 2026-10-02), so a column it does not name is unclassified, not
  proven neutral.
- `action.action_type` is a nested object on the live API, not a string. Use
  `action.reference("ACTION_TYPE").display` for the label.
- Resolving every body costs two extra requests per action (item fetch, then
  memo). `get_ticket_context(rfc, resolve_action_bodies=False)` skips it when
  you only need the list.
- A profile restriction on the actions sub-resource surfaces as
  `EasyvistaAuthError` (403); the context bundle degrades to `[]` rather than
  failing.
- `update_action` takes only an `action_id`, no `rfc_number` — passing the
  nested `requests/{rfc}/actions/{id}` shape (as `create_action` and
  `list_actions` do) is not how this one works, and the nested form is
  rejected with HTTP 403 anyway.
- `list_actions(fields=...)` has two silent footguns: `fields="*"` is not a
  wildcard (it reduces to `ACTION_ID` alone), and a dotted path like
  `"DESCRIPTION.HREF"` is silently dropped rather than raising.
- **`list_actions` returns ONE page and does not paginate.** The cap is
  `config.default_max_rows`; a ticket with more actions than that is truncated
  with **no error**, and the call discards the envelope's total so nothing in the
  result reveals it. A freshly created ticket already carries about twelve
  actions (most workflow-generated), so a busy ticket crosses a default cap
  easily. The same cap truncates `get_ticket_context`'s `actions` and
  `TicketContext.to_markdown()`'s rendered log — for a comment sync, that means
  silently missing comments on exactly the busiest tickets. **Use
  `iter_actions(rfc)`** when a whole log matters, or raise
  `EasyvistaConfig.default_max_rows` to widen the single page.
- **`iter_actions`' pagination is not live-verified.** It assumes the
  `offset`/`@next` contract every other search on this API follows, but unlike
  `iter_tickets` that has not been measured on the `actions` endpoint. If the
  endpoint ignores `offset`, page two repeats page one and the sweep never
  terminates. Bound it with `max_records` the first time you point it at a
  ticket whose action count you do not already know.
- **`update_action`'s return value is an unverified echo.** The PUT's response
  body has never been captured, and the parser falls back to the raw body when
  there are no records — so if the API answers empty or HREF-only, you get an
  `Action` whose every field is `None`. Re-read with `get_action` instead of
  reading fields off the returned object.
- `Action` names its timestamps `created_at`/`updated_at` where `Request` and
  `Employee` use `creation_date_ut`/`last_update` for the identical wire
  columns. `getattr(record, "last_update")` raises `AttributeError` on an
  `Action`; for code spanning record types, go through `classify_fields()` or
  `.reference()`, where the wire alias is uniform.
- **On the effort columns, `''` and `'0'` are different answers.**
  `elapsed_time` (minutes), `time_cost`, `contractual_cost`, `start_date_ut` and
  `end_date_ut` are declared as of 0.3.0. `''` means the column does not apply
  to this record and reads as `None`; `'0'` / `'0,00'` means it applies and is
  zero, and reads as `0` / `Decimal("0.00")`. Do not normalise the two together
  — that erases the only signal saying whether a record tracks effort at all.
  The costs are exact `Decimal`s parsed from the API's decimal comma; an amount
  with a grouping separator raises rather than being guessed at, and because a
  page is validated all at once that fails the whole `list_actions` call.
- **`ACTION_LABEL_*` is the workflow STEP's label, not the action type's name**
  (measured 2026-09-02, 1500 rows). Type 20 appeared under six labels:
  `Analyse et résolution`, `Traitement`, `Traitement du refus`, `Traitement de
  la demande`, `test` and `notif`. For the non-workflow
  types (94, 95, 7) it is stable and is the real type name; for workflow types
  it varies row to row, so never key on it. Types 14, 27 and 28 have an empty
  label in every language column at both list and item level — the API cannot
  name them, and only the admin console can.
