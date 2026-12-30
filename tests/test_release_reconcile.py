from unittest.mock import patch

import pytest

from deploy import reconcile


def deployment(image, available=1):
    return {
        "metadata": {"resourceVersion": "7"},
        "spec": {
            "replicas": 1,
            "template": {"spec": {"containers": [{"name": "papervault", "image": image}]}},
        },
        "status": {"availableReplicas": available},
    }


def test_same_digest_skips_rollout():
    with patch.object(reconcile, "deployment", return_value=deployment("same")) as api, \
         patch.object(reconcile, "main_digest", return_value="same"):
        reconcile.reconcile()
        api.assert_called_once_with()


def test_only_image_is_patched_with_version_guard():
    with patch.object(reconcile, "deployment", return_value=deployment("old")) as api, \
         patch.object(reconcile, "main_digest", return_value="new"):
        reconcile.reconcile()
        api.assert_called_with([
            {"op": "test", "path": "/metadata/resourceVersion", "value": "7"},
            {"op": "replace", "path": "/spec/template/spec/containers/0/image", "value": "new"},
        ])


def test_unavailable_deployment_is_left_alone():
    with patch.object(reconcile, "deployment", return_value=deployment("old", 0)) as api, \
         patch.object(reconcile, "main_digest", return_value="new"):
        with pytest.raises(RuntimeError):
            reconcile.reconcile()
        api.assert_called_once_with()
