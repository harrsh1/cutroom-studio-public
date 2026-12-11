import logging
import json
from .config import settings


def configure():
    for logger in ("httpx", "httpcore", "botocore", "urllib3", "uvicorn.access"):
        logging.getLogger(logger).setLevel(logging.WARNING)
    c = settings()
    if c.sentry_dsn:
        import sentry_sdk

        def strip(event, hint):
            for key in ("request", "breadcrumbs", "extra", "contexts"):
                event.pop(key, None)
            return event

        sentry_sdk.init(
            dsn=c.sentry_dsn, send_default_pii=False, include_local_variables=False, before_send=strip
        )
    if c.otlp_endpoint:
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider = TracerProvider()
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=c.otlp_endpoint)))
        trace.set_tracer_provider(provider)


def event(name, **fields):
    logging.getLogger("cutroom").warning(json.dumps({"event": name, **fields}))
