# Odoo 19 AI Sales Agent

**Developed by Tuhin Das**  
*AI Engineering | ERP Automation | Software Development*  

- **Email**: tuhindas9073@gmail.com  
- **GitHub**: https://github.com/oooosonuoooo  
- **LinkedIn**: https://www.linkedin.com/in/tuhin-das-728020270/  
- **Portfolio**: https://drive.google.com/drive/folders/19pjViIKyjfyRd-ovCmQJS_MXIs93l74Q  

## Overview
Proof of concept for a native AI-powered Sales assistant module (`ai_sales_agent`) for **Odoo 19 Community Edition**. It is in active integration and acceptance work; the architecture and source are present, but the end-to-end acceptance gate is not yet complete.

## Current verification status
At the latest shared status snapshot, Odoo 19 and PostgreSQL 18 containers were healthy, direct ORM fixture checks had passed, and the recorded host unit suite reported 55 passing checks. Those results do not establish a successful installation of the custom module or passing browser-driven chat and quotation workflows. The Antigravity runtime remains disabled by default and its allowed-user list is empty until entitlement and authorization are confirmed. See the [test status](docs/testing/test-status.md) for the evidence dates, boundaries, and outstanding checks.

## Architecture Highlights
- **Native OWL 2 UI source** is provided for an assistant under *Sales → AI Assistant*; integrated browser acceptance is still in progress.
- **Zero `sudo()` & Zero Raw SQL** for business data queries and mutations.
- **Data Minimization**: Real/fictional business database rows are queried locally inside the user's Odoo `request.env` and rendered deterministically without exposing database records to external AI services.
- **Least-Privilege AI Runtime**: Host worker communicates with Odoo over a Unix domain socket (`0660`) with HMAC-SHA256 authentication and launches `agy` inside Linux `bwrap` namespace isolation (`--clearenv`, `--sandbox`, `--disable-slash-commands`).
- **Protected Deployment**: Local Docker stack (`odoo:19.0` + `postgres:18-alpine`) fronted by Cloudflare Tunnel with email access restrictions (`--allowed-mail`).

The local documentation source and build configuration are in `docs/` and `mkdocs.yml`. They intentionally report unfinished acceptance and deployment checks.

## Attribution & Open-Source Notice
Built with Odoo 19 Community Edition (LGPL-3.0). Custom module `ai_sales_agent` is licensed under LGPL-3.0. All third-party copyrights and Odoo trademarks belong to their respective owners. Portions of implementation, testing, and documentation were developed with AI engineering assistance under the supervision of Tuhin Das.
