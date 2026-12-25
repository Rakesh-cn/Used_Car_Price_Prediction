"""Flask application: Used Car Price Prediction System."""
import hmac
import logging
import os
import secrets
import threading

from flask import (Flask, abort, jsonify, render_template, request, send_file,
                   session)

from src import analytics, predict
from src.config import CLEAN_DATA_PATH
from src.predict import ModelNotAvailableError, ValidationError

logger = logging.getLogger("used_car_app")


def create_app(test_config=None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        ADMIN_TOKEN=os.environ.get("ADMIN_TOKEN", ""),  # empty => /train disabled
        MAX_CONTENT_LENGTH=16 * 1024,                   # requests are tiny JSON/forms
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)
    train_lock = threading.Lock()

    # ---------------------------------------------------------------- helpers
    def csrf_token() -> str:
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return session["csrf_token"]

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["format_inr"] = predict.format_inr

    def api_error(message, status=400):
        return jsonify({"success": False, "error": message}), status

    def safe_options():
        try:
            return analytics.get_options(), None
        except analytics.DatasetUnavailableError as exc:
            return None, str(exc)

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return resp

    # ------------------------------------------------------------------ pages
    @app.route("/")
    def index():
        try:
            stats, error = analytics.dataset_stats(), None
        except analytics.DatasetUnavailableError as exc:
            stats, error = None, str(exc)
        return render_template("index.html", stats=stats, error=error,
                               metrics=analytics.load_metrics())

    @app.route("/predict", methods=["GET", "POST"])
    def predict_page():
        options, error = safe_options()
        if request.method == "GET" or options is None:
            return render_template("predict.html", options=options, error=error, form={})

        token = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(token, expected):
            abort(400)
        form = request.form.to_dict()
        try:
            result = predict.predict_with_details(form)
        except ValidationError as exc:
            return render_template("predict.html", options=options, error=str(exc), form=form), 400
        except ModelNotAvailableError as exc:
            return render_template("predict.html", options=options, error=str(exc), form=form), 503
        return render_template("result.html", result=result)

    @app.route("/dataset")
    def dataset_page():
        options, error = safe_options()
        return render_template("dataset.html", options=options, error=error)

    @app.route("/analytics")
    def analytics_page():
        _, error = safe_options()
        return render_template("analytics.html", error=error)

    @app.route("/model-performance")
    def model_performance():
        return render_template("model_performance.html", metrics=analytics.load_metrics())

    @app.route("/about")
    def about():
        return render_template("about.html")

    @app.route("/download-dataset")
    def download_dataset():
        if not CLEAN_DATA_PATH.exists():
            abort(404)
        return send_file(CLEAN_DATA_PATH, mimetype="text/csv", as_attachment=True,
                         download_name="Cleaned_Car_data.csv")

    # -------------------------------------------------------------------- API
    @app.route("/api/predict", methods=["POST"])
    def api_predict():
        # JSON-only: browsers cannot send cross-site application/json without a CORS
        # preflight, so this endpoint is not exposed to classic CSRF form posts.
        if not request.is_json:
            return api_error("Content-Type must be application/json.", 415)
        payload = request.get_json(silent=True)
        if payload is None:
            return api_error("Invalid or empty JSON body.")
        try:
            return jsonify(predict.predict_with_details(payload))
        except ValidationError as exc:
            return api_error(str(exc), 400)
        except analytics.DatasetUnavailableError as exc:
            return api_error(str(exc), 503)
        except ModelNotAvailableError as exc:
            return api_error(str(exc), 503)

    @app.route("/api/companies")
    def api_companies():
        options, error = safe_options()
        if options is None:
            return api_error(error, 503)
        return jsonify({"success": True, "companies": options["companies"]})

    @app.route("/api/models")
    def api_models():
        options, error = safe_options()
        if options is None:
            return api_error(error, 503)
        return jsonify({"success": True, "models": options["models"],
                        "name_to_company": options["name_to_company"]})

    @app.route("/api/fuel-types")
    def api_fuel_types():
        options, error = safe_options()
        if options is None:
            return api_error(error, 503)
        return jsonify({"success": True, "fuel_types": options["fuel_types"]})

    @app.route("/api/dataset")
    def api_dataset():
        try:
            return jsonify({"success": True, **analytics.query_dataset(request.args.to_dict())})
        except analytics.DatasetUnavailableError as exc:
            return api_error(str(exc), 503)

    @app.route("/api/analytics")
    def api_analytics():
        try:
            return jsonify({"success": True, **analytics.compute_analytics()})
        except analytics.DatasetUnavailableError as exc:
            return api_error(str(exc), 503)

    @app.route("/train", methods=["POST"])
    def train():
        """Developer-only retraining. Disabled unless ADMIN_TOKEN is set; send it as X-Admin-Token."""
        expected = app.config["ADMIN_TOKEN"]
        supplied = request.headers.get("X-Admin-Token", "")
        if not expected or not hmac.compare_digest(supplied, expected):
            return api_error("Not authorised.", 403)
        if not train_lock.acquire(blocking=False):
            return api_error("Training is already running.", 409)
        try:
            from src.data_preprocessing import DataPreprocessingError, run_preprocessing
            from src.train_model import train as train_model
            try:
                run_preprocessing()
                metrics = train_model()
            except (DataPreprocessingError, FileNotFoundError) as exc:
                return api_error(str(exc), 500)
            analytics.clear_caches()
            predict.clear_model_cache()
            return jsonify({"success": True, "r2": metrics["r2"], "mae": metrics["mae"],
                            "rmse": metrics["rmse"]})
        finally:
            train_lock.release()

    # ----------------------------------------------------------------- errors
    def wants_json():
        return request.path.startswith("/api/") or request.path == "/train"

    @app.errorhandler(400)
    def bad_request(_):
        if wants_json():
            return api_error("Bad request.", 400)
        return render_template("error.html", code=400, title="Request could not be verified",
                               message="Please reload the page and try again."), 400

    @app.errorhandler(404)
    def not_found(_):
        if wants_json():
            return api_error("Resource not found.", 404)
        return render_template("error.html", code=404, title="Page not found",
                               message="The page you are looking for does not exist."), 404

    @app.errorhandler(405)
    def not_allowed(_):
        if wants_json():
            return api_error("Method not allowed.", 405)
        return render_template("error.html", code=405, title="Method not allowed",
                               message="That action is not supported on this page."), 405

    @app.errorhandler(413)
    def too_large(_):
        return api_error("Request is too large.", 413)

    @app.errorhandler(Exception)
    def unexpected(exc):
        from werkzeug.exceptions import HTTPException
        if isinstance(exc, HTTPException):
            return exc
        logger.exception("Unhandled error")  # details go to the log, never to the user
        if wants_json():
            return api_error("Something went wrong. Please try again.", 500)
        return render_template("error.html", code=500, title="Something went wrong",
                               message="An unexpected error occurred. Please try again."), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
