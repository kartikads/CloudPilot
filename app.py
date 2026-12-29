
import os
import re
import json
import sqlite3
import base64
import urllib.request
import urllib.parse
import urllib.error

from flask import Flask, render_template, jsonify, request, redirect, url_for

app = Flask(__name__)

DATABASE = "cloudpilot.db"

JENKINS_URL = os.environ.get("JENKINS_URL", "http://localhost:8080").rstrip("/")
JENKINS_JOB = os.environ.get("JENKINS_JOB", "CloudPilot-Test")
JENKINS_USER = os.environ.get("JENKINS_USER", "")
JENKINS_API_TOKEN = os.environ.get("JENKINS_API_TOKEN", "")


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    connection = get_db_connection()
    connection.execute("""
        CREATE TABLE IF NOT EXISTS firewall_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            deployment_type TEXT NOT NULL,
            protocol TEXT NOT NULL,
            port INTEGER NOT NULL,
            source TEXT NOT NULL,
            action TEXT NOT NULL
        )
    """)
    connection.commit()
    connection.close()


initialize_database()


def trigger_jenkins(git_url, deployment_type):
    if not JENKINS_USER or not JENKINS_API_TOKEN:
        return False, "Jenkins credentials are not configured."

    job_path = "/".join(
        urllib.parse.quote(part, safe="")
        for part in JENKINS_JOB.split("/")
    )
    base_url = f"{JENKINS_URL}/job/{job_path}"

    credentials = f"{JENKINS_USER}:{JENKINS_API_TOKEN}"
    encoded_credentials = base64.b64encode(
        credentials.encode()
    ).decode()

    headers = {
        "Authorization": f"Basic {encoded_credentials}"
    }

    try:
        crumb_request = urllib.request.Request(
            f"{JENKINS_URL}/crumbIssuer/api/json",
            headers=headers
        )

        try:
            with urllib.request.urlopen(
                crumb_request, timeout=15
            ) as response:
                crumb_data = json.loads(response.read().decode())

            headers[crumb_data["crumbRequestField"]] = crumb_data["crumb"]

        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise

        parameters = urllib.parse.urlencode({
            "GIT_URL": git_url,
            "DEPLOY_TARGET": deployment_type
        }).encode()

        build_request = urllib.request.Request(
            f"{base_url}/buildWithParameters",
            data=parameters,
            headers=headers,
            method="POST"
        )

        with urllib.request.urlopen(
            build_request, timeout=20
        ) as response:
            return True, "Jenkins deployment pipeline has been triggered."

    except urllib.error.HTTPError as error:
        return False, f"Jenkins returned HTTP error {error.code}."

    except Exception as error:
        return False, f"Could not contact Jenkins: {error}"


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/deploy/<deployment_type>")
def deploy(deployment_type):
    if deployment_type == "public":
        return render_template(
            "configure.html",
            deployment_type="Public Cloud",
            platform="AWS EC2"
        )

    elif deployment_type == "private":
        return render_template(
            "configure.html",
            deployment_type="Private Cloud",
            platform="VirtualBox"
        )

    return "Invalid deployment type", 404


@app.route("/save-configuration", methods=["POST"])
def save_configuration():
    deployment_type = request.form.get("deployment_type")
    platform = request.form.get("platform")
    pipeline = request.form.get("pipeline")
    hypervisor = request.form.get("hypervisor", "Not applicable")
    git_url = request.form.get("git_url", "").strip()

    if deployment_type not in ["Private Cloud", "Public Cloud"]:
        return jsonify({"error": "Invalid deployment type."}), 400

    if pipeline != "Jenkins":
        return jsonify({"error": "Please select Jenkins."}), 400

    if deployment_type == "Public Cloud":
        return jsonify({
            "error": "Public Cloud deployment will be enabled after the private deployment workflow is tested."
        }), 400

    if not re.fullmatch(
        r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?",
        git_url
    ):
        return jsonify({
            "error": "Enter a valid public GitHub repository URL."
        }), 400

    success, message = trigger_jenkins(git_url, "PRIVATE")

    if not success:
        return jsonify({"error": message}), 500

    return jsonify({
        "message": message,
        "deployment_type": deployment_type,
        "platform": platform,
        "pipeline": pipeline,
        "hypervisor": hypervisor,
        "repository": git_url
    })


@app.route("/firewall")
def firewall():
    deployment_type = request.args.get(
        "deployment_type", "Private Cloud"
    )

    connection = get_db_connection()
    rules = connection.execute(
        "SELECT * FROM firewall_rules WHERE deployment_type = ?",
        (deployment_type,)
    ).fetchall()
    connection.close()

    return render_template(
        "firewall.html",
        rules=rules,
        deployment_type=deployment_type
    )


@app.route("/firewall/add", methods=["POST"])
def add_firewall_rule():
    deployment_type = request.form.get("deployment_type")
    protocol = request.form.get("protocol")
    port = request.form.get("port", type=int)
    source = request.form.get("source", "").strip()
    action = request.form.get("action")

    if (
        deployment_type not in ["Public Cloud", "Private Cloud"]
        or protocol not in ["TCP", "UDP"]
        or port is None
        or not 1 <= port <= 65535
        or not source
        or len(source) > 50
        or action not in ["ALLOW", "DENY"]
    ):
        return "Invalid firewall rule. Please check your inputs.", 400

    connection = get_db_connection()
    connection.execute("""
        INSERT INTO firewall_rules
        (deployment_type, protocol, port, source, action)
        VALUES (?, ?, ?, ?, ?)
    """, (deployment_type, protocol, port, source, action))
    connection.commit()
    connection.close()

    return redirect(
        url_for("firewall", deployment_type=deployment_type)
    )


@app.route("/firewall/delete/<int:rule_id>", methods=["POST"])
def delete_firewall_rule(rule_id):
    deployment_type = request.form.get("deployment_type")

    connection = get_db_connection()
    connection.execute("""
        DELETE FROM firewall_rules
        WHERE id = ? AND deployment_type = ?
    """, (rule_id, deployment_type))
    connection.commit()
    connection.close()

    return redirect(
        url_for("firewall", deployment_type=deployment_type)
    )


@app.route("/api/status")
def status():
    return jsonify({
        "project": "CloudPilot",
        "message": "CloudPilot backend is running!",
        "status": "success"
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
