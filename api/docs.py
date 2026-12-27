from flask import Blueprint, abort, current_app, jsonify, send_from_directory
from swagger_ui_bundle import swagger_ui_path
from .openapi import specification

docs = Blueprint('api_docs', __name__, url_prefix='/api')


@docs.before_request
def enabled():
    if not current_app.config['API_DOCS_ENABLED']:
        abort(404)


@docs.get('/openapi.json')
def schema():
    return jsonify(specification(current_app))


@docs.get('/docs/<filename>')
def asset(filename):
    if filename not in {'swagger-ui-bundle.js','swagger-ui.css'}:
        abort(404)
    return send_from_directory(swagger_ui_path, filename)


@docs.get('/docs')
def index():
    return """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Sonary API v1</title><link rel="stylesheet" href="/api/docs/swagger-ui.css">
    <div id="swagger"></div><script src="/api/docs/swagger-ui-bundle.js"></script>
    <script>
    SwaggerUIBundle({url:'/api/openapi.json',dom_id:'#swagger',validatorUrl:null,
      persistAuthorization:false,requestInterceptor:async req=>{
        const url=new URL(req.url,location.origin);
        if(url.origin!==location.origin) throw Error('Only same-origin requests are allowed');
        if(url.pathname.startsWith('/api/v1/internal/')) {
          req.credentials='omit';
        } else if(['POST','PUT','PATCH','DELETE'].includes(req.method.toUpperCase())) {
          const r=await fetch('/auth/csrf',{cache:'no-store'});
          req.headers['X-CSRFToken']=(await r.json()).csrf_token;
        }
        return req;
      }});
    </script></html>"""
