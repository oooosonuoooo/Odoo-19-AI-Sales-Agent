# Odoo 19 AI Sales Agent

**Developed by Tuhin Das**  
*AI Engineering | ERP Automation | Software Development*  

- **Email**: tuhindas9073@gmail.com  
- **GitHub**: https://github.com/oooosonuoooo  
- **LinkedIn**: https://www.linkedin.com/in/tuhin-das-728020270/  
- **Portfolio**: https://drive.google.com/drive/folders/19pjViIKyjfyRd-ovCmQJS_MXIs93l74Q  

## Overview
Native AI-powered Sales assistant module (`ai_sales_agent`) for **Odoo 19 Community Edition**, powered by an isolated **Google Antigravity CLI** runtime worker, a lightweight **local SQLite FTS5 + BM25 RAG engine**, strict **Odoo ORM RBAC/record-rule enforcement**, and a **two-stage transactional confirmation workflow** built in Odoo 19 OWL 2.

## Architecture Highlights
- **Native OWL 2 UI** integrated directly under *Sales → AI Assistant*.
- **Zero `sudo()` & Zero Raw SQL** for business data queries and mutations.
- **Data Minimization**: Real/fictional business database rows are queried locally inside the user's Odoo `request.env` and rendered deterministically without exposing database records to external AI services.
- **Least-Privilege AI Runtime**: Host worker communicates with Odoo over a Unix domain socket (`0660`) with HMAC-SHA256 authentication and launches `agy` inside Linux `bwrap` namespace isolation (`--clearenv`, `--sandbox`, `--disable-slash-commands`).
- **Protected Deployment**: Local Docker stack (`odoo:19.0` + `postgres:18-alpine`) fronted by Cloudflare Tunnel with email access restrictions (`--allowed-mail`).

## Attribution & Open-Source Notice
Built with Odoo 19 Community Edition (LGPL-3.0). Custom module `ai_sales_agent` is licensed under LGPL-3.0. All third-party copyrights and Odoo trademarks belong to their respective owners. Portions of implementation, testing, and documentation were developed with AI engineering assistance under the supervision of Tuhin Das.
