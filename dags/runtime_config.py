"""Runtime configuration shared by Airflow DAG entrypoints."""

from __future__ import annotations

from airflow.models import Variable
from kubernetes.client import models as k8s


def get_setting(name: str) -> str:
    """Require a configured Airflow variable."""
    value = Variable.get(name)
    if not value.strip():
        raise ValueError(f"Empty Airflow variable: {name}")
    return value


def churn_data_volume() -> k8s.V1Volume:
    return k8s.V1Volume(
        name="churn-data-mount",
        host_path=k8s.V1HostPathVolumeSource(
            path=get_setting("CHURN_DATA_HOST_PATH"),
        ),
    )


def churn_data_mount() -> k8s.V1VolumeMount:
    return k8s.V1VolumeMount(
        name="churn-data-mount",
        mount_path=get_setting("CHURN_DATA_MOUNT_PATH"),
        read_only=False,
    )


def db_secret_ref() -> list[k8s.V1EnvFromSource]:
    return [
        k8s.V1EnvFromSource(
            secret_ref=k8s.V1SecretEnvSource(
                name=get_setting("CHURN_DB_SECRET_NAME"),
            ),
        )
    ]
