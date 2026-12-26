import pytest

from mock_server.store import Store


@pytest.mark.unit
def test_create_and_advance_to_stable() -> None:
    store = Store()
    record = store.create_instance({"engine": "postgres-public", "instanceName": "n1"}, "ok")
    assert record.status == "PENDING"
    store.advance(record.instance_id)
    store.advance(record.instance_id)
    updated = store.get(record.instance_id)
    assert updated is not None
    assert updated.status == "STABLE"
    assert updated.vm_id
    assert store.list_vms()


@pytest.mark.unit
def test_delete_removes_vm() -> None:
    store = Store()
    record = store.create_instance({"engine": "mysql-public"}, "ok")
    store.advance(record.instance_id)
    store.advance(record.instance_id)
    vm_id = store.get(record.instance_id).vm_id  # type: ignore[union-attr]
    assert store.delete(record.instance_id)
    assert store.get_vm(vm_id) is None  # type: ignore[arg-type]


@pytest.mark.unit
def test_unknown_engine() -> None:
    store = Store()
    with pytest.raises(ValueError):
        store.create_instance({"engine": "nope"}, "ok")


@pytest.mark.unit
def test_slow_needs_more_polls() -> None:
    store = Store()
    record = store.create_instance({"engine": "mysql-ha"}, "slow")
    for _ in range(4):
        store.advance(record.instance_id)
    assert store.get(record.instance_id).status == "PROVISIONING"  # type: ignore[union-attr]
    store.advance(record.instance_id)
    assert store.get(record.instance_id).status == "STABLE"  # type: ignore[union-attr]


@pytest.mark.unit
def test_find_vm_by_ip() -> None:
    store = Store()
    record = store.create_instance({"engine": "postgres-private"}, "ok")
    store.advance(record.instance_id)
    store.advance(record.instance_id)
    ip = store.get(record.instance_id).public_ip  # type: ignore[union-attr]
    assert store.find_vm_by_ip(ip or "") is not None


@pytest.mark.unit
def test_reset() -> None:
    store = Store()
    store.create_instance({"engine": "mysql-public"}, "ok")
    store.reset()
    assert store.list_instances() == []
