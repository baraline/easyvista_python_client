"""Builders for the ticket ``actions`` sub-resource.

``list_actions`` rides the generic search builder over the top-level ``/actions``
resource (unwrapping the :class:`SearchResult` to a bare list). ``create_action``
posts a bare body nested under the parent request, which does not fit the flat-CRUD
engine, so it stays a small bespoke override alongside the ``ACTIONS`` descriptor.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from .._transport import RequestSpec
from ..filters import ev_equals_filter
from ..models.action import Action, ActionUpdate, PostAction, PostTask
from ..pagination import SearchResult, extract_records
from .descriptor import ResourceDescriptor, build_get, build_search, build_update

ACTIONS: ResourceDescriptor[Action] = ResourceDescriptor(
    path="actions", envelope_key="actions", model=Action
)


def _require_action_id(action_id: object) -> str:
    """Return ``action_id`` as the digit string ``actions/{id}`` addresses.

    ``PUT actions/{rfc_number}`` is the vendor's END-ACTION route, on the same
    path template as ``PUT actions/{action_id}`` (tier 1,
    https://docs.easyvista.com/docs/webservice-rest.md). An RFC number here
    would therefore not edit one action: it addresses the end-action route
    instead, where an ``end_action`` body naming no ``action_id`` ends every
    open action on the ticket. ``Action.action_id`` is legitimately
    ``None`` across this package (a create response carries none; a projection
    without ``ACTION_ID`` drops it), so ``None`` is refused rather than
    addressing ``actions/None``.
    """
    if action_id is None or isinstance(action_id, (bool, float)):
        raise ValueError(f"an action id must be a positive integer, got {action_id!r}")
    text = str(action_id).strip()
    if not (text.isascii() and text.isdigit()) or int(text) <= 0:
        raise ValueError(
            f"an action id must be a positive integer, got {action_id!r}; an RFC "
            "number addresses the end-action route on the same path instead"
        )
    return text


def build_create_action(
    rfc_number: str,
    payload: PostAction,
    *,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], Action]]:
    # Create is nested under the request, one action per call, with a bare body
    # (NOT wrapped in an ``actions`` array) — verified against a live instance.
    spec = RequestSpec("POST", f"requests/{rfc_number}/actions", json=payload.to_api())

    def parse(data: Any) -> Action:
        # The envelope key is passed explicitly: a deployment echoing the
        # created record under an ``actions`` wrapper would otherwise hand
        # ``model_validate`` the wrapper itself, and ``extra="allow"`` accepts
        # it silently with every declared field ``None``.
        records = extract_records(data, ACTIONS.envelope_key)
        return Action.model_validate(records[0] if records else data, context=context)

    return spec, parse


def build_create_task(
    rfc_number: str,
    payload: PostTask,
    *,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], Action]]:
    """Build ``POST requests/{rfc}/tasks`` -- an action created already ENDED.

    Two differences from :func:`build_create_action`, both measured live
    2026-08-28. The body is **flat** at the root where the action create wraps
    its fields, and the record arrives with ``END_DATE_UT`` and
    ``STATUS_ID_ON_TERMINATE`` already set, so it renders in the ticket history
    with its text instead of as an open row with none.
    """
    spec = RequestSpec("POST", f"requests/{rfc_number}/tasks", json=payload.to_api())

    def parse(data: Any) -> Action:
        # Same envelope reasoning as build_create_action's parser.
        records = extract_records(data, ACTIONS.envelope_key)
        return Action.model_validate(records[0] if records else data, context=context)

    return spec, parse


def build_search_actions(
    rfc_number: str,
    *,
    fields: Iterable[str] | str | None = None,
    max_rows: int | None = None,
    offset: int | None = None,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], SearchResult[Action]]]:
    """One page of a ticket's actions, envelope included.

    Filters the TOP-LEVEL ``/actions`` resource by request number, because
    there is no nested list route to prefer. In the instance OpenAPI document
    (``GET {api_root}/swagger``, read 2026-08-27 -- authoritative for that
    deployment's routes) ``requests/{rfc_number}/actions`` declares **POST
    only**, while the list and item operations live on ``/actions`` and
    ``/actions/{id}``. That is a topology fact, not a permission verdict, and
    the difference matters: an unknown path on this API answers **403**, not
    404 (measured live; date not recorded), so a 403 alone can never say
    whether a route is denied or simply absent. An earlier note here read the
    nested path's rejection as "Unauthorized Method" and inferred a profile
    restriction; the route does not exist. The
    filter is re-applied on every page. A blank or unsafe ``rfc_number`` raises:
    ``,`` is a live combinator, so a raw value could list another ticket's
    actions.

    ``fields`` grants any scalar requested, but never the memo bodies
    (``DESCRIPTION`` and ``COMMENT`` stay HREF objects), and ``fields="*"``
    reduces to ``ACTION_ID`` alone.

    The envelope carries ``@next``, which is what makes ``offset`` paging
    possible. That contract is unverified on this endpoint -- see
    ``EasyvistaClient.iter_actions``.
    """
    search = ev_equals_filter("REQUEST.RFC_NUMBER", rfc_number)
    if search is None:
        raise ValueError("rfc_number is required to list a ticket's actions")
    return build_search(
        ACTIONS,
        search=search,
        fields=fields,
        max_rows=max_rows,
        offset=offset,
        context=context,
    )


def build_list_actions(
    rfc_number: str,
    *,
    fields: Iterable[str] | str | None = None,
    max_rows: int | None = None,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], list[Action]]]:
    """One page of a ticket's actions, as a bare list.

    :func:`build_search_actions` with the envelope dropped. Returns a single
    page: a ticket with more actions than ``max_rows`` is truncated silently,
    and the dropped envelope leaves the caller no way to detect it.
    ``EasyvistaClient.iter_actions`` pages instead.
    """
    spec, parse_search = build_search_actions(
        rfc_number, fields=fields, max_rows=max_rows, context=context
    )

    def parse(data: Any) -> list[Action]:
        return parse_search(data).records

    return spec, parse


def build_get_action(
    action_id: str | int,
    *,
    fields: Iterable[str] | str | None = None,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], Action]]:
    """Fetch ONE action by id.

    The item-level record is far richer than the list endpoint's: the note text
    a caller passed as ``PostAction.description`` comes back through a
    ``DESCRIPTION`` Memo sub-resource that ``list_actions`` does not return at
    all (verified live). Uses the **top-level** ``actions/{id}`` path because
    it is the only one: the instance OpenAPI document read 2026-08-27 declares
    no ``requests/{rfc}/actions/{id}`` route at all. See
    :func:`build_search_actions` for why the HTTP 403 an earlier note recorded
    against that path was never evidence of a permission restriction.

    ``fields`` projects the item read, as on the list.
    """
    return build_get(ACTIONS, action_id, fields=fields, context=context)


def build_update_action(
    action_id: str | int,
    payload: ActionUpdate,
    *,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], Action]]:
    """Edit one action, via the TOP-LEVEL ``actions/{id}`` path.

    ``PUT`` and ``PATCH`` are declared on ``actions/{id}`` and nowhere else:
    the instance OpenAPI document read 2026-08-27 has no nested
    ``requests/{rfc}/actions/{id}`` route to send them to. See
    :func:`build_search_actions` for why the HTTP 403 an earlier note recorded
    against that path did not distinguish a denied route from an absent one.

    The id must be a positive integer -- see ``_require_action_id`` for why an
    RFC number is refused.
    """
    record_id = _require_action_id(action_id)
    return build_update(ACTIONS, record_id, payload, context=context)


#: The body keys a reassignment sends. ``group_id`` is the lower-case spelling
#: the 2026-10-02 census found stored (one instance, 2/2 tickets), so the
#: upper-case retry was never needed. ``done_by_id`` is the same lower-case
#: convention as ``PostAction``; a person written with it was stored
#: (measured 2026-11-04 and 2026-11-30, one instance).
_REASSIGN_GROUP_KEY = "group_id"
_REASSIGN_DONE_BY_KEY = "done_by_id"

#: The person value that clears an action's person. Measured 2026-11-30 on one
#: instance (Service Manager 2025.3, two tickets, so it may not generalise):
#: ``null`` and ``""`` are refused with HTTP 590 ("Could not convert variant of
#: type (Null) into type (OleStr)") on both PUT and PATCH, while an integer is
#: stored as sent, with no check that it names an employee. ``0`` names none,
#: so it is the clear; the action then reads ``DONE_BY_ID`` 0, not empty.
_CLEARED_DONE_BY = 0


def _positive_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer, got {value!r}")
    return value


def build_reassign_action(
    action_id: str | int,
    *,
    group_id: int | None = None,
    done_by_id: int | None = None,
    clear_done_by: bool = False,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], Action]]:
    """Build ``PUT actions/{id}`` reassigning an action to a group and/or person.

    The vendor documents no reassignment route: the UI's transfer is a wizard,
    and ``PUT actions/{id}`` accepts "all the fields from the AM_ACTION table
    except" a list that does not name the group or done-by columns (tier 1,
    https://docs.easyvista.com/docs/rest-api-update-an-action.md). What this
    write does was measured, not documented -- see the client's
    ``reassign_action``.

    The id must be a positive integer, as for :func:`build_update_action`;
    ``group_id`` and ``done_by_id`` must be positive integers.
    ``clear_done_by=True`` empties the action's person instead of naming one,
    so it cannot be combined with ``done_by_id``. At least one of the three is
    required.
    """
    path_id = _require_action_id(action_id)
    if not isinstance(clear_done_by, bool):
        raise ValueError(f"clear_done_by must be a bool, got {clear_done_by!r}")
    if clear_done_by and done_by_id is not None:
        raise ValueError("reassign_action takes done_by_id or clear_done_by, not both")
    body: dict[str, int] = {}
    if group_id is not None:
        body[_REASSIGN_GROUP_KEY] = _positive_int(group_id, "group_id")
    if done_by_id is not None:
        body[_REASSIGN_DONE_BY_KEY] = _positive_int(done_by_id, "done_by_id")
    if clear_done_by:
        body[_REASSIGN_DONE_BY_KEY] = _CLEARED_DONE_BY
    if not body:
        raise ValueError("reassign_action needs group_id, done_by_id or clear_done_by")
    spec = RequestSpec("PUT", f"actions/{path_id}", json=body)

    def parse(data: Any) -> Action:
        records = extract_records(data, ACTIONS.envelope_key)
        return Action.model_validate(records[0] if records else data, context=context)

    return spec, parse


def build_end_action(
    rfc_number: str,
    *,
    action_id: str | int | None = None,
    end_all: bool = False,
    end_date: str | None = None,
    start_date: str | None = None,
    elapsed_time: int | str | None = None,
    doneby_mail: str | None = None,
    context: dict[str, Any] | None = None,
) -> tuple[RequestSpec, Callable[[Any], Action]]:
    """Build the ``{"end_action": {...}}`` PUT spec -- report an action as done.

    Note the addressing, which is the first thing to get wrong: the path
    segment is the **ticket's RFC number**, not the action id. The action is
    named in the *body*. Sending the id in the path answers 404 even when the
    body names it too (measured 2026-09-01).

    The route and the wrapper are the vendor's own:
    https://docs.easyvista.com/docs/rest-api-finish-an-action-attached-to-an-incident-request.md
    The vendor documents ``action_id`` omitted as ending **every open action on
    the ticket**. This builder does not let that happen by omission: it is
    reachable only through ``end_all=True``, and a bare ``action_id=None`` is
    refused.

    That guard is not defensive styling. ``Action.action_id`` is legitimately
    ``None`` across this package -- :func:`build_create_action`'s response
    carries no id at all, and any ``fields=`` projection that omits
    ``ACTION_ID`` yields rows without one -- so forwarding an id a caller
    *thought* they had would otherwise select the bulk form silently. Compare
    ``delete_document``, which refuses a document with no id rather than
    addressing the collection. See the client's ``end_action`` for what ending
    measurably does to a ticket.

    Dates take the instance's own ``DATE_FORMAT``, so they are passed through
    as strings rather than accepting a ``datetime`` this package would have to
    format on a guess -- the same reasoning as
    :func:`~easyvista_python_client.resources.requests.build_close_ticket`'s
    ``end_date``. On the verified instance that format is
    ``dd/mm/yyyy hh:mm:ss`` and **ISO 8601 is refused** with HTTP 590 "Invalid
    End Date" (measured 2026-09-01 on one instance -- one instance, one date,
    so it may not generalise). ``elapsed_time`` is a number of **minutes**.

    ``action_id`` must be a positive integer, as for ``update_action``: it is
    sent as an integer, and a blank, an RFC number or any other value is
    refused rather than named in the body.

    A blank ``rfc_number`` is refused rather than allowed to build ``PUT
    actions/``, which addresses the collection instead of a ticket.
    """
    if not rfc_number or not rfc_number.strip():
        raise ValueError(
            "rfc_number is required to end an action: the path segment is the "
            "ticket's RFC number, not the action id. Blank would address "
            "'actions/' -- the collection -- instead of a ticket."
        )
    if action_id is None and not end_all:
        raise ValueError(
            "end_action needs an action_id. Omitting it is the vendor's "
            "'end every open action on this ticket' form, which on a ticket "
            "whose only open action is its workflow step ends that step and "
            "moves the ticket's status -- so it must be asked for explicitly "
            "with end_all=True. Note that action_id is legitimately None all "
            "over this package (create_action's response carries no id, and a "
            "fields= projection without ACTION_ID drops it), which is exactly "
            "the case this refusal is here to catch: recover the id by "
            "diffing list_actions across the create."
        )
    if action_id is not None and end_all:
        raise ValueError(
            "pass either action_id or end_all=True, not both: end_all is the "
            "id-less form, so naming an action contradicts it."
        )
    end: dict[str, Any] = {}
    if action_id is not None:
        # An integer on the wire, as ``update_action`` addresses one: a blank
        # or an RFC number is no action id, and would otherwise let the
        # client's pre-flight read address the collection (``GET actions/``).
        end["action_id"] = int(_require_action_id(action_id))
    if start_date is not None:
        end["start_date"] = start_date
    if end_date is not None:
        end["end_date"] = end_date
    if elapsed_time is not None:
        end["elapsed_time"] = elapsed_time
    if doneby_mail is not None:
        end["doneby_mail"] = doneby_mail
    spec = RequestSpec("PUT", f"actions/{rfc_number}", json={"end_action": end})

    def parse(data: Any) -> Action:
        # Same envelope reasoning as build_create_action's parser. The measured
        # response is HREF-only and names the parent REQUEST, so the Action
        # this returns is empty by construction -- see the client method.
        records = extract_records(data, ACTIONS.envelope_key)
        return Action.model_validate(records[0] if records else data, context=context)

    return spec, parse
