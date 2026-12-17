
from flask import Flask, render_template, jsonify, request, redirect, url_for
import sqlite3

app = Flask(__name__)

DATABASE = "cloudpilot.db"


# Connect to SQLite database
def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


# Create firewall table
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

    return jsonify({
        "message": "Configuration received successfully!",
        "deployment_type": deployment_type,
        "platform": platform,
        "pipeline": pipeline,
        "hypervisor": hypervisor
    })


# Display firewall rules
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


# Add a firewall rule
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


# Delete a firewall rule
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
