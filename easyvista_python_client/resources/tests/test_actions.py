import pytest

from easyvista_python_client.models.action import (
    Action,
    ActionUpdate,
    PostAction,
    PostTask,
)
from easyvista_python_client.resources import actions as a
from easyvista_python_client.resources.actions import (
    build_get_action,
    build_list_actions,
    build_update_action,
)


def test_action_accepts_object_action_type():
    # The live list returns ACTION_TYPE as a nested object, not a string.
    act = Action.model_validate(
        {"ACTION_ID": 1, "ACTION_TYPE": {"ACTION_TYPE_ID": "7", "NAME_FR": "Prise"}}
    )
    assert act.action_id == 1
    assert isinstance(act.action_type, dict)


def test_build_create_action_bare_body_and_path():
    spec, parser = a.build_create_action(
        "I1", PostAction(action_type_id=94, group_id=3, description="looking into it")
    )
    assert spec.method == "POST"
    assert spec.path == "requests/I1/actions"
    assert spec.json == {
        "action_type_id": 94,
        "group_id": 3,
        "description": "looking into it",
    }
    parsed = parser({"records": [{"ACTION_ID": 9, "COMMENT": "looking into it"}]})
    assert parsed.action_id == 9


def test_build_create_action_custom_fields_prefix():
    spec, _ = a.build_create_action(
        "I1",
        PostAction(action_type_id=94, group_id=3, custom_fields={"team": "L2"}),
    )
    assert spec.json == {"action_type_id": 94, "group_id": 3, "e_team": "L2"}


def test_build_list_actions_uses_top_level_filtered_endpoint():
    spec, parser = a.build_list_actions("I1")
    assert spec.method == "GET"
    assert spec.path == "actions"
    assert spec.params == {"search": 'REQUEST.RFC_NUMBER:"I1"'}
    parsed = parser({"records": [{"ACTION_ID": 1}, {"ACTION_ID": 2}]})
    assert [x.action_id for x in parsed] == [1, 2]


def test_build_list_actions_rejects_unsafe_rfc():
    """An RFC number with a quote is a caller bug; there is no sensible fallback.

    Left raw it could append a ',' condition and list another ticket's actions.
    """
    with pytest.raises(ValueError):
        a.build_list_actions('I240101_0001",REQUEST.RFC_NUMBER:"I240101_0002')


@pytest.mark.parametrize("rfc", ["", "   "])
def test_build_list_actions_rejects_blank_rfc(rfc):
    """A blank rfc_number must not degrade into an unfiltered list.

    ev_equals_filter returns None for blank input, and passing search=None to
    build_search would list EVERY ticket's actions — the same class of failure
    this fix exists to prevent, arriving by a different route.
    """
    with pytest.raises(ValueError):
        a.build_list_actions(rfc)


def test_build_list_actions_filters_by_rfc():
    spec, _ = a.build_list_actions("I240101_0001")
    assert spec.params["search"] == 'REQUEST.RFC_NUMBER:"I240101_0001"'


def test_list_actions_passes_a_fields_projection_through():
    """EV-R3: the projection is what makes comment metadata 1 request, not N."""
    spec, _parse = build_list_actions(
        "I240101_0001", fields=["ACTION_ID", "CREATION_DATE_UT", "LAST_UPDATE"]
    )
    assert spec.params["fields"] == "ACTION_ID,CREATION_DATE_UT,LAST_UPDATE"
    assert spec.params["search"] == 'REQUEST.RFC_NUMBER:"I240101_0001"'


def test_list_actions_accepts_a_bare_string_projection():
    spec, _parse = build_list_actions("I240101_0001", fields="ACTION_ID,LAST_UPDATE")
    assert spec.params["fields"] == "ACTION_ID,LAST_UPDATE"


def test_list_actions_omits_fields_when_not_requested():
    """Absent, not empty: `fields=` with no value is not the same request."""
    spec, _parse = build_list_actions("I240101_0001")
    assert "fields" not in spec.params


def test_list_actions_sends_the_row_cap_explicitly_when_given_one():
    """The cap must be the CLIENT's, not the server's unstated default.

    This call returns one page and does not paginate, so whoever owns the cap
    owns where the action log gets truncated. Every sibling search on the client
    injects ``config.default_max_rows``; this one used to be the single search
    that deferred to the server (25 on the verified instance), which a caller
    could neither see nor raise.
    """
    spec, _parse = build_list_actions("I240101_0001", max_rows=200)
    assert spec.params["max_rows"] == 200


def test_build_get_action_targets_the_top_level_path():
    spec, _ = build_get_action(52990)
    assert spec.method == "GET"
    # Top-level actions/{id}: the nested requests/{rfc}/actions/{id} is 403.
    assert spec.path == "actions/52990"


def test_build_get_action_parses_an_enveloped_record():
    _, parse = build_get_action(52990)
    action = parse({"actions": [{"ACTION_ID": 52990}]})
    assert action.action_id == 52990


def test_update_action_uses_the_top_level_path():
    """The nested requests/{rfc}/actions/{id} form returns 403 (verified live)."""
    spec, _parse = build_update_action(57483, ActionUpdate(description="edited"))
    assert spec.method == "PUT"
    assert spec.path == "actions/57483"
    assert spec.json == {"description": "edited"}


def test_update_action_drops_unset_fields():
    spec, _parse = build_update_action(1, ActionUpdate(description="only this"))
    assert "comment" not in spec.json


def test_build_search_actions_exposes_the_envelope_a_pager_needs():
    """The parser yields the whole ``SearchResult``, so ``@next`` is readable."""
    spec, parse = a.build_search_actions("I240101_0001")
    assert spec.path == "actions"
    result = parse(
        {
            "records": [{"ACTION_ID": 1}, {"ACTION_ID": 2}],
            "record_count": "2",
            "total_record_count": "3",
            "@next": "https://ev.test/api/v1/acme/actions?offset=2",
        }
    )
    assert [x.action_id for x in result.records] == [1, 2]
    assert result.total_record_count == 3
    assert result.next_url == "https://ev.test/api/v1/acme/actions?offset=2"


def test_build_search_actions_sends_the_offset():
    spec, _parse = a.build_search_actions("I240101_0001", max_rows=25, offset=50)
    assert spec.params["offset"] == 50
    assert spec.params["max_rows"] == 25


def test_build_search_actions_keeps_the_rfc_filter_on_every_page():
    """A page-2 request that lost the filter would sweep the whole table."""
    spec, _parse = a.build_search_actions("I240101_0001", offset=25)
    assert spec.params["search"] == 'REQUEST.RFC_NUMBER:"I240101_0001"'


@pytest.mark.parametrize("rfc", ["", "   ", 'x",REQUEST.RFC_NUMBER:"y'])
def test_build_search_actions_refuses_an_unsafe_or_blank_rfc(rfc):
    """The guard is shared with ``build_list_actions``."""
    with pytest.raises(ValueError):
        a.build_search_actions(rfc)


# --- the create parsers name their envelope ---------------------------------
#
# Both passed `extract_records(data)` with no envelope key. A deployment
# echoing the created record under an `actions` wrapper handed
# `model_validate` the wrapper itself, and `extra="allow"` accepted it
# silently -- so the assert below is on `action_id`, not on the type: the old
# code returned a perfectly well-formed `Action` with every field `None`.


def test_build_create_action_unwraps_an_actions_envelope():
    _, parser = a.build_create_action(
        "I1", PostAction(action_type_id=94, group_id=3)
    )
    assert parser({"actions": [{"ACTION_ID": 9}]}).action_id == 9


def test_build_create_action_unwraps_a_capital_a_actions_envelope():
    _, parser = a.build_create_action(
        "I1", PostAction(action_type_id=94, group_id=3)
    )
    assert parser({"Actions": [{"ACTION_ID": 9}]}).action_id == 9


def test_build_create_task_unwraps_an_actions_envelope():
    _, parser = a.build_create_task("I1", PostTask(action_type_id=94, group_id=3))
    assert parser({"actions": [{"ACTION_ID": 9}]}).action_id == 9


def test_build_end_action_addresses_the_ticket_not_the_action():
    """The path segment is the RFC; the action is named in the body.

    Getting this backwards is the documented failure mode -- ``actions/{id}``
    answers 404 for this verb even when the body names the action too.
    """
    spec, _ = a.build_end_action(
        "I1", action_id=42, end_date="01/09/2026 17:23:51", elapsed_time=15
    )
    assert spec.method == "PUT"
    assert spec.path == "actions/I1"
    assert spec.json == {
        "end_action": {
            "action_id": 42,
            "end_date": "01/09/2026 17:23:51",
            "elapsed_time": 15,
        }
    }


def test_build_end_action_refuses_a_bare_missing_action_id():
    """The id-less bulk form must be asked for, never arrived at by omission.

    ``Action.action_id`` is legitimately ``None`` across this package -- a
    create response carries no id, and a ``fields=`` projection without
    ``ACTION_ID`` drops it -- so forwarding one would otherwise select the
    vendor's "end every open action" form in silence.
    """
    with pytest.raises(ValueError, match="end_all"):
        a.build_end_action("I1", end_date="01/09/2026 17:00:00")


def test_build_end_action_end_all_reaches_the_wire_without_an_action_id():
    """Asked for explicitly, the bulk form omits the key rather than nulling it."""
    spec, _ = a.build_end_action("I1", end_all=True, elapsed_time=15)
    assert spec.json == {"end_action": {"elapsed_time": 15}}
    assert "action_id" not in spec.json["end_action"]


def test_build_end_action_refuses_action_id_and_end_all_together():
    """They are contradictory: end_all IS the id-less form."""
    with pytest.raises(ValueError):
        a.build_end_action("I1", action_id=5, end_all=True)


@pytest.mark.parametrize("value", [0, "0"])
def test_build_end_action_sends_a_falsy_elapsed_time(value):
    """``is not None``, not truthiness.

    Zero minutes is a legitimate value the server stores; a truthiness check
    would drop it silently and the action would end with an empty
    ``ELAPSED_TIME`` instead.
    """
    spec, _ = a.build_end_action("I1", action_id=1, elapsed_time=value)
    assert spec.json["end_action"]["elapsed_time"] == value


def test_build_end_action_never_turns_a_falsy_action_id_into_the_bulk_form():
    """``action_id=0`` is refused, not read as "no id" and not sent.

    Truthiness must not decide between naming an action and the id-less bulk
    form (``is not None`` does); and 0 is not a valid action id at all, so it
    is refused with the rest of the non-positive ids.
    """
    with pytest.raises(ValueError, match="action id"):
        a.build_end_action("I1", action_id=0)


@pytest.mark.parametrize("good", [42, "42", " 42 "])
def test_build_end_action_puts_the_action_id_in_the_body_as_an_integer(good):
    spec, _ = a.build_end_action("I1", action_id=good)
    assert spec.json == {"end_action": {"action_id": 42}}
    assert type(spec.json["end_action"]["action_id"]) is int


@pytest.mark.parametrize(
    "bad", ["I250101_00001", "", "  ", 0, -1, "-1", True, "12a", "²", 1.5]
)
def test_build_end_action_refuses_anything_but_a_positive_action_id(bad):
    """The same rule as ``update_action``: an RFC number or a blank is no action id.

    A blank would also make the client's pre-flight read address the
    collection (``GET actions/``), whose first row says nothing about the
    action being ended.
    """
    with pytest.raises(ValueError, match="action id"):
        a.build_end_action("I1", action_id=bad)


def test_build_end_action_passes_start_date_through():
    """``start_date`` is the fix for the server's offset-shifted derived one."""
    spec, _ = a.build_end_action(
        "I1", action_id="7", start_date="01/09/2026 17:00:00",
        end_date="01/09/2026 17:15:00", elapsed_time="15", doneby_mail="a@b.c",
    )
    assert spec.json["end_action"] == {
        "action_id": 7,
        "start_date": "01/09/2026 17:00:00",
        "end_date": "01/09/2026 17:15:00",
        "elapsed_time": "15",
        "doneby_mail": "a@b.c",
    }


@pytest.mark.parametrize("rfc", ["", "   "])
def test_build_end_action_refuses_a_blank_rfc(rfc):
    """Blank would build ``PUT actions/`` -- the collection, not a ticket."""
    with pytest.raises(ValueError):
        a.build_end_action(rfc, action_id=1)


def test_build_end_action_parses_the_href_only_response_without_raising():
    """The measured response is href-only and names the parent REQUEST.

    It carries no ACTION_ID, so the parsed Action is empty by construction --
    the point of this test is that it parses rather than that it is useful.
    """
    _, parser = a.build_end_action("I1", action_id=1)
    parsed = parser({"HREF": "https://host/api/v1/50004/requests/I1"})
    assert parsed.action_id is None


@pytest.mark.parametrize(
    "bad", ["I250101_00001", "", "  ", 0, -1, "-1", True, None, "12a", "²", 1.5]
)
def test_build_update_action_refuses_anything_but_a_positive_action_id(bad):
    """``PUT actions/{rfc_number}`` is the end-action route on the same template.

    An RFC number where an action id belongs would not edit one action: it
    would address the end-action route, where an ``end_action`` body naming no
    ``action_id`` ends every open action on the ticket.
    """
    with pytest.raises(ValueError, match="action id"):
        build_update_action(bad, ActionUpdate(description="x"))


@pytest.mark.parametrize("good", [60350, "60350", " 60350 "])
def test_build_update_action_addresses_the_digit_string(good):
    spec, _ = build_update_action(good, ActionUpdate(description="x"))
    assert spec.path == "actions/60350"


def test_build_get_action_can_project_fields():
    spec, _ = build_get_action(42, fields=["ACTION_ID", "WORKFLOW_ID"])
    assert spec.path == "actions/42"
    assert spec.params == {"fields": "ACTION_ID,WORKFLOW_ID"}


def test_build_reassign_action_puts_the_group_and_person():
    spec, _ = a.build_reassign_action(60350, group_id=57, done_by_id=12)
    assert (spec.method, spec.path) == ("PUT", "actions/60350")
    assert spec.json == {a._REASSIGN_GROUP_KEY: 57, a._REASSIGN_DONE_BY_KEY: 12}


def test_build_reassign_action_sends_only_what_it_was_given():
    spec, _ = a.build_reassign_action(60350, group_id=57)
    assert spec.json == {a._REASSIGN_GROUP_KEY: 57}
    spec, _ = a.build_reassign_action(60350, done_by_id=12)
    assert spec.json == {a._REASSIGN_DONE_BY_KEY: 12}


def test_build_reassign_action_clears_the_person_with_zero():
    """null and "" are refused 590 by the server; 0 names no employee."""
    from easyvista_python_client.workflow import workflow_triggers

    spec, _ = a.build_reassign_action(60350, group_id=57, clear_done_by=True)
    assert spec.json == {a._REASSIGN_GROUP_KEY: 57, a._REASSIGN_DONE_BY_KEY: 0}
    assert not workflow_triggers(spec.method, spec.path, spec.json)
    spec, _ = a.build_reassign_action(60350, clear_done_by=True)
    assert spec.json == {a._REASSIGN_DONE_BY_KEY: 0}


def test_build_reassign_action_refuses_a_person_and_a_clear_together():
    with pytest.raises(ValueError, match="not both"):
        a.build_reassign_action(60350, done_by_id=12, clear_done_by=True)


def test_build_reassign_action_needs_a_target():
    with pytest.raises(ValueError, match="group_id, done_by_id"):
        a.build_reassign_action(60350)


@pytest.mark.parametrize("bad", [0, -3, True, "57", 1.0])
def test_build_reassign_action_refuses_a_non_positive_or_non_int_id(bad):
    with pytest.raises(ValueError):
        a.build_reassign_action(60350, group_id=bad)
    with pytest.raises(ValueError):
        a.build_reassign_action(60350, done_by_id=bad)


def test_build_reassign_action_refuses_an_rfc_as_the_action():
    with pytest.raises(ValueError, match="action id"):
        a.build_reassign_action("I250101_00001", group_id=57)


def test_build_reassign_action_parses_an_empty_echo_without_raising():
    _, parser = a.build_reassign_action(60350, group_id=57)
    assert parser({}).action_id is None
    assert parser({"records": [{"ACTION_ID": 60350, "GROUP_ID": 57}]}).group_id == 57


def test_build_reassign_action_body_is_not_a_workflow_effect():
    """The group and person are data the workflow reads, not workflow state."""
    from easyvista_python_client.workflow import workflow_triggers

    spec, _ = a.build_reassign_action(60350, group_id=57, done_by_id=12)
    assert not workflow_triggers(spec.method, spec.path, spec.json)
