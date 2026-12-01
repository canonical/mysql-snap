# Copyright 2025 Canonical Ltd.
# See LICENSE file for licensing details.

import subprocess
import time

import yaml


def test_all_apps():
    with open("snap/snapcraft.yaml") as file:
        snapcraft = yaml.safe_load(file)

    override = {}
    skip = []

    snap_apps = snapcraft["apps"]
    snap_name = snapcraft["name"]

    for app, data in snap_apps.items():
        if bool(data.get("daemon")) or app in skip:
            continue

        # The app named as the snap itself is exposed as a bare command.
        if app == snap_name:
            command = snap_name
        else:
            command = f"{snap_name}.{app}"

        print(f"Running {command}...")
        subprocess.check_output(
            f"sudo {command} {override.get(app, '--version')}".split()
        )


def test_version():
    with open("snap/snapcraft.yaml") as file:
        snapcraft = yaml.safe_load(file)
        snap_version = snapcraft["version"]
        snap_name = snapcraft["name"]

        # The database service may be down (e.g. when this test runs after
        # test_all_services), so make sure it is up and accepting queries.
        subprocess.run(
            f"sudo snap start {snap_name}.mysqld".split(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        app_version = None
        for _ in range(30):
            try:
                app_version = (
                    subprocess.check_output(
                        [
                            "sudo",
                            snap_name,
                            "--user=root",
                            "--skip-column-names",
                            "--execute=SELECT @@version;",
                        ]
                    )
                    .decode()
                    .strip()
                )
                break
            except subprocess.CalledProcessError:
                time.sleep(2)

        # The server reports the full distro package version
        # (e.g. 8.4.13-0ubuntu0.26.04.2); compare the upstream part only.
        assert app_version is not None
        assert app_version.split("-")[0] == snap_version


def test_all_services():
    with open("snap/snapcraft.yaml") as file:
        snapcraft = yaml.safe_load(file)

    skip = []

    snap_apps = snapcraft["apps"]
    snap_name = snapcraft["name"]

    for app, data in snap_apps.items():
        if not bool(data.get("daemon")) or app in skip:
            continue

        print(f"Running {snap_name}.{app}...")
        subprocess.check_output(f"sudo snap start {snap_name}.{app}".split())

        time.sleep(5)
        service = subprocess.check_output(f"snap services {snap_name}.{app}".split())
        subprocess.check_output(f"sudo snap stop {snap_name}.{app}".split())

        assert "active" in service.decode()
