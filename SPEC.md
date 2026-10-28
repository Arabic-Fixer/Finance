{\rtf1\ansi\ansicpg1252\cocoartf2870
\cocoatextscaling0\cocoaplatform0{\fonttbl\f0\fswiss\fcharset0 Helvetica;\f1\fnil\fcharset0 .AppleSystemUIFontMonospaced-Regular;}
{\colortbl;\red255\green255\blue255;\red255\green255\blue255;\red19\green19\blue19;}
{\*\expandedcolortbl;;\cssrgb\c100000\c100000\c100000\c92941;\cssrgb\c9804\c9804\c9804;}
\paperw11900\paperh16840\margl1440\margr1440\vieww11520\viewh8400\viewkind0
\pard\tx720\tx1440\tx2160\tx2880\tx3600\tx4320\tx5040\tx5760\tx6480\tx7200\tx7920\tx8640\pardirnatural\partightenfactor0

\f0\fs24 \cf0 Read SPEC.md fully. You are building the MVP of "AI Privacy Toolbox",\
a bilingual (Arabic/English, RTL) web app that protects and prepares\
financial documents for AI use.\
\
Do NOT write application code yet. First produce:\
\
1. A repo structure (monorepo: /frontend React+TS+Vite, /backend FastAPI,\
   /worker Celery, /tests, /docker).\
2. A CLAUDE.md with: stack decisions, coding conventions, how to run\
   tests, and these non-negotiable rules:\
   - Never log or persist document contents outside temp storage.\
   - Never alter a financial value silently; flag uncertainty instead.\
   - No external AI API calls anywhere in the codebase.\
   - Every output reports rows extracted / flagged / uncertain.\
3. A build plan for Milestone 1 only, broken into small tasks.\
4. A list of open questions or spec ambiguities you need answered.\
\
Stop and wait for my approval of the plan.\
\
\
\pard\pardeftab720\partightenfactor0

\f1\fs26 \cf2 \cb3 \expnd0\expndtw0\kerning0
\outl0\strokewidth0 \strokec2 # AI Privacy Toolbox\
## Product Requirements and Technical Specification\
\
**Version:** 1.1  \
**Date:** October 2026  \
**Product type:** Bilingual, web-based document-processing toolbox  \
**Initial markets:** Arab world, with English support  \
**Business model:** Freemium  \
**Core purpose:** Protect sensitive information and prepare documents for safe, efficient AI use.\
\
---\
\
## 1. Product vision\
\
Build an iLovePDF-style website that allows ordinary users, accountants, bookkeepers and small businesses to prepare confidential documents for AI analysis.\
\
Users should be able to open the website, choose a tool, upload a document, process it, review the result and download the prepared file without installing software or using a command line.\
\
The platform will process documents on its own servers. It may use server-side OCR, document extraction, specialized processing libraries and other computational resources to support complex files.\
\
### Core value proposition\
\
**Protect your documents. Prepare them for AI. Get more useful results with less unnecessary data.**\
\
The product combines:\
\
- Privacy protection through sensitive-data detection, masking and removal.\
- Document conversion and structured data extraction.\
- Accounting-specific validation and error detection.\
- Compact, AI-ready exports.\
- A simple self-service experience in Arabic and English.\
\
The service must never send document contents to an external AI provider unless the user explicitly requests and authorizes a feature that requires it.\
\
---\
\
## 2. Target customers\
\
### Individual AI users\
\
People who use ChatGPT, Claude, Gemini and other AI tools to understand bills, invoices, bank statements, contracts and spreadsheets.\
\
### Freelance accountants and bookkeepers\
\
Professionals who handle confidential financial documents for multiple clients and need consistent masking, reliable extraction and structured exports.\
\
### Small businesses\
\
Finance and administration teams that use AI to analyze transactions, compare invoices, categorize expenditure and prepare financial reports.\
\
### Larger accounting firms\
\
Future customers requiring batch processing, standardized workflows, administrative controls, audit trails and formal security assurances.\
\
The MVP should prioritize individuals and small professional practices.\
\
---\
\
## 3. Product scope\
\
### 3.1 MVP tools\
\
**Tool A: Protect a document for AI**\
\
Accept digitally generated PDFs, CSV files and Excel workbooks.\
\
Detect and offer to mask or remove:\
\
- Personal names.\
- Company and supplier names.\
- IBANs and bank account numbers.\
- Email addresses and telephone numbers.\
- Tax identification numbers.\
- Postal addresses.\
- Employee and customer identifiers.\
- User-defined confidential terms.\
\
Users must review detected items before exporting.\
\
Use consistent pseudonyms, such as `PERSON_001` and `SUPPLIER_001`, to preserve relationships between transactions.\
\
**Tool B: PDF to AI-ready CSV**\
\
Extract tables from digitally generated PDFs and generate structured CSV files.\
\
Preserve available fields such as transaction dates, descriptions, reference numbers, debit amounts, credit amounts, currencies and running balances.\
\
Flag ambiguous columns and uncertain extractions. Never silently invent missing financial values.\
\
**Tool C: Make a document AI-ready**\
\
Convert supported PDFs, CSV files and Excel workbooks into clean, compact representations.\
\
Remove redundant page headers, blank rows, irrelevant formatting and repeated labels where safe. Preserve meaningful financial information.\
\
Offer CSV and Markdown exports, with JSON as an additional format where appropriate.\
\
**Tool D: Validate a bank statement**\
\
Where the necessary fields are available, check:\
\
Opening balance + credits - debits = closing balance.\
\
Also flag possible duplicate transactions, missing fields, inconsistent totals and uncertain extraction results.\
\
A successful balance check must not be represented as proof that every transaction was extracted correctly.\
\
### 3.2 Later features\
\
- OCR for scanned PDFs.\
- Invoice-to-structured-data conversion.\
- Batch processing.\
- Cross-document pseudonym consistency.\
- Encrypted, reversible pseudonym mappings.\
- Additional Arabic and regional banking formats.\
- Accounting software exports.\
- Secure PDF redaction.\
- Document comparison.\
- Saved processing presets.\
- Team accounts and professional workflows.\
\
### 3.3 Excluded from the MVP\
\
- A full accounting system.\
- Automatic bookkeeping transactions.\
- Automated tax filing.\
- Unreviewed financial decisions.\
- Sending files to external AI providers without explicit user authorization.\
- Guaranteed anonymization.\
\
---\
\
## 4. Website experience\
\
The homepage should resemble a modern online document toolbox.\
\
Organize the tools into four categories:\
\
1. Protect documents.\
2. Convert PDFs and spreadsheets.\
3. Prepare documents for AI.\
4. Validate financial data.\
\
Each tool should provide a simple workflow:\
\
1. Select or drag in a file.\
2. Configure the operation.\
3. Upload the file securely.\
4. Process the document on the platform's servers.\
5. Preview extracted data and detected issues.\
6. Correct errors or approve transformations.\
7. Download the output.\
8. Delete the uploaded source and generated files according to the service's retention policy.\
\
The interface should clearly indicate whether processing is in progress, whether the output has passed validation and whether any issues remain.\
\
### Arabic and English\
\
Provide a complete bilingual interface with proper right-to-left support.\
\
Test mixed Arabic-English documents, Arabic-Indic and Western numerals, date formats, decimal separators, account numbers and financial tables.\
\
The interface must display financial values and identifiers correctly in both languages without changing their underlying values.\
\
---\
\
## 5. Server-side technical architecture\
\
### Recommended technology stack\
\
- **Frontend:** React and TypeScript.\
- **Backend API:** Python with FastAPI.\
- **Background jobs:** Celery or an equivalent task queue.\
- **Message broker:** Redis or another suitable queue service.\
- **Document processing:** PDF.js where appropriate, PyMuPDF, pdfplumber, openpyxl and carefully selected CSV-processing libraries.\
- **OCR:** Tesseract or another suitable OCR engine, with Arabic language support.\
- **Database:** PostgreSQL for accounts, subscriptions, job metadata and operational records.\
- **Temporary file storage:** Private object storage or encrypted temporary disk storage with automatic expiration.\
- **Deployment:** Containerized services with controlled access, monitoring and automated security updates.\
- **Payments:** A payment provider supporting the intended markets and subscription model.\
\
Library choices must be reviewed for licensing, maintenance, security history, performance and Arabic-language support.\
\
### Processing pipeline\
\
**Stage 1: Upload**\
\
Accept supported files through authenticated or anonymous upload sessions. Enforce file-size limits, format checks, request limits and upload quotas.\
\
**Stage 2: Validation and isolation**\
\
Validate the document structure, reject unsupported formats and isolate processing jobs. Treat every uploaded document as potentially malformed or malicious.\
\
**Stage 3: Extraction**\
\
Extract PDF text and tables, parse spreadsheets and CSV files, and apply OCR when necessary.\
\
**Stage 4: Normalization**\
\
Standardize column names, date formats, numeric representations and currency fields without changing the underlying financial values.\
\
**Stage 5: Sensitive-data detection**\
\
Identify personal information, account identifiers, supplier details and custom confidential terms.\
\
**Stage 6: Transformation**\
\
Apply masking, redaction, table cleaning, document conversion and compact AI-ready formatting.\
\
**Stage 7: Validation**\
\
Check data consistency, financial arithmetic, extraction warnings and output completeness.\
\
**Stage 8: Export**\
\
Generate the requested output and provide a temporary, access-controlled download link.\
\
**Stage 9: Cleanup**\
\
Delete source documents, intermediate files and generated outputs when their permitted retention period expires, or earlier when the user requests deletion.\
\
---\
\
## 6. Privacy and security requirements\
\
Because documents will reach your servers, privacy must be enforced through architecture, access controls and retention policies rather than through a claim that files never leave the user's device.\
\
### 6.1 Data protection\
\
- Use HTTPS for all file transfers.\
- Encrypt stored documents using appropriate encryption at rest.\
- Keep encryption keys separate from the data they protect.\
- Use private storage buckets and short-lived, access-controlled download links.\
- Isolate processing jobs and prevent one user from accessing another user's files.\
- Apply strict access controls to administrative tools.\
- Never include document contents in application logs, analytics or crash reports.\
- Avoid third-party tracking scripts on upload and processing pages.\
- Use malware scanning and safe document-processing practices.\
- Maintain dependency scanning, patch management and incident-response procedures.\
\
### 6.2 Data retention\
\
Adopt a clearly documented retention policy.\
\
A proposed initial policy is:\
\
- Delete uploaded source files and intermediate processing files automatically after processing and delivery, with a short maximum retention window.\
- Keep generated downloads available only for a limited period, such as one hour, unless the user explicitly chooses a longer retention option.\
- Allow users to delete files and processing jobs immediately.\
- Do not retain document contents for product analytics, advertising or model training.\
- Keep operational logs limited to necessary metadata and retention periods.\
\
The implementation must enforce these policies technically. Do not claim immediate deletion if backups, queues or storage replicas retain copies.\
\
### 6.3 External AI providers\
\
Document preparation must not automatically send content to ChatGPT, Claude, Gemini or another external AI service.\
\
If an AI-powered feature is introduced later, it must:\
\
- Explain what information will be transmitted and to whom.\
- Obtain explicit user authorization.\
- Transmit only the information required for the requested operation.\
- Apply configured provider-retention and privacy controls where available.\
- Clearly distinguish third-party processing from the platform's own processing.\
\
### 6.4 Pseudonymization and redaction\
\
Pseudonymization replaces identifiable details with consistent placeholders but does not necessarily make the document anonymous.\
\
True PDF redaction must remove or irreversibly sanitize the affected underlying content, not merely draw black rectangles over visible text.\
\
Metadata, annotations, embedded files and other relevant document elements must be considered during redaction.\
\
### 6.5 Legal and compliance requirements\
\
Assess applicable privacy and data-protection requirements, including GDPR where relevant, before public launch.\
\
Prepare a privacy policy, terms of service, data-processing terms for professional customers, a subprocessor list, deletion procedures and an incident-response plan.\
\
Do not advertise GDPR compliance or certification until the relevant controls and legal review support that claim.\
\
---\
\
## 7. Financial accuracy and quality assurance\
\
Build a representative test corpus containing:\
\
- Multi-page statements.\
- Multiple currencies.\
- Negative and positive amounts.\
- Different decimal and thousands separators.\
- Arabic and English descriptions.\
- Mixed numeral systems.\
- Repeated or missing headers.\
- Wrapped descriptions.\
- Debit and credit columns.\
- Duplicates and missing rows.\
- Malformed documents.\
- Scanned documents for OCR testing.\
\
For every supported document type, measure extraction completeness, financial-value accuracy, sensitive-data detection and processing time.\
\
The interface must report the number of rows extracted, rows flagged for review, uncertain fields and validation results.\
\
A failed balance check should be explained. A successful check must not be described as proof of completeness.\
\
---\
\
## 8. Freemium business model\
\
### Free plan\
\
- No account required for basic tools.\
- Basic document masking.\
- PDF-to-CSV for supported documents.\
- Basic AI-ready exports.\
- Basic financial validation.\
- Limited file sizes and daily processing quotas.\
- Arabic and English interfaces.\
\
### Premium plan\
\
- Larger files.\
- Batch processing.\
- Advanced OCR.\
- Multi-document pseudonym consistency.\
- Advanced financial validation.\
- Specialized accounting exports.\
- Saved processing presets.\
- Higher processing quotas.\
- Professional workflows and priority processing.\
\
### Initial pricing hypotheses\
\
| Plan | Proposed test price |\
|---|---:|\
| Free | \'800 |\
| Individual | \'805\'9610/month |\
| Professional | \'8015\'9630/month |\
| Team | \'8039\'9679/month |\
\
These are experimental price ranges, not validated market prices.\
\
### Cost management\
\
Server-side processing creates real operating costs, including CPU, memory, storage, bandwidth, OCR and security monitoring.\
\
The free plan must therefore have sustainable limits. Use quotas based on file size, processing complexity and frequency, not simply the number of files.\
\
Monitor cost per successful job and contribution margin by plan before expanding the free tier.\
\
Do not sell document contents or use confidential financial data for advertising.\
\
---\
\
## 9. Competitive differentiation\
\
The product competes with general-purpose PDF websites, accounting-specific statement converters and document-anonymization tools.\
\
Its primary differentiation should be the combination of:\
\
- Privacy protection before AI use.\
- Accounting-aware extraction.\
- Financial validation.\
- Compact AI-ready exports.\
- Arabic-English document support.\
- A simple self-service experience.\
- Free entry-level tools and affordable professional plans.\
\
Do not compete solely on bank-statement conversion or basic masking.\
\
Test the product against existing alternatives using the same representative documents. Compare extraction completeness, masking accuracy, financial integrity, processing speed, usability and total cost.\
\
Avoid unsupported marketing claims such as \'93100% accurate\'94 or \'93completely anonymous.\'94\
\
---\
\
## 10. Validation plan\
\
### Phase 1: Customer interviews\
\
Interview 15\'9620 potential customers, including ordinary AI users, freelance accountants, small accounting firms and small-business finance staff.\
\
Ask them to demonstrate how they currently prepare confidential documents for AI. Identify the actual pain points, frequency of use and existing alternatives.\
\
### Phase 2: Working prototype\
\
Build three core tools:\
\
1. Protect a document for AI.\
2. Convert a financial PDF to CSV.\
3. Validate and prepare the extracted data for AI.\
\
Use synthetic or explicitly authorized documents.\
\
Test Arabic and English layouts, extraction completeness, sensitive-data detection, financial-value preservation and secure deletion.\
\
### Phase 3: Private beta\
\
Recruit 30\'9650 users.\
\
Measure successful exports, abandonment, correction rates, repeat usage, processing costs, support requests and paid-feature interest.\
\
Do not collect document contents in analytics.\
\
### Phase 4: Paid validation\
\
Offer paid plans to users who have successfully completed workflows.\
\
Test actual purchases and repeat usage rather than relying on stated willingness to pay.\
\
### Initial success criteria\
\
- At least 10 of 20 interviewees report a recurring document-preparation problem.\
- At least 15 beta users successfully complete a real workflow.\
- At least 70% of users who start a supported workflow complete an export.\
- At least five users agree to pay for the product or a pilot.\
- No known critical privacy leak.\
- No silent financial-value alteration in the validated test corpus.\
- Processing costs remain sustainable under the proposed free and paid quotas.\
\
These are proposed decision thresholds, not industry benchmarks.\
\
---\
\
## 11. Development roadmap\
\
**Milestone 1: Foundation**\
\
Build the bilingual interface, upload workflow, backend API, job queue and secure temporary storage.\
\
**Milestone 2: Privacy tools**\
\
Implement sensitive-data detection, masking, review and secure export. Test file isolation, access control and deletion.\
\
**Milestone 3: Accounting extraction**\
\
Implement PDF, CSV and Excel processing, transaction normalization, balance checks and correction workflows.\
\
**Milestone 4: AI preparation**\
\
Implement compact exports, schema descriptions, token estimation and output previews.\
\
**Milestone 5: Beta and monetization**\
\
Conduct accuracy, usability and security testing. Introduce paid plans after the core workflows are reliable.\
\
---\
\
## 12. Definition of done\
\
The first public release is ready when:\
\
- Users can complete the three core workflows without mandatory registration.\
- Arabic and English interfaces work correctly.\
- Supported files are processed on the platform's servers.\
- Files are protected in transit and at rest.\
- Cross-user file access is prevented and tested.\
- Sensitive-data detection supports review and correction.\
- Financial transformations preserve validated values.\
- Extraction uncertainty is reported clearly.\
- Download links expire and retention policies are enforced.\
- The application does not send documents to external AI services without explicit authorization.\
- Privacy documentation accurately describes server-side processing.\
- The codebase includes tests, deployment instructions, dependency documentation and a reproducible build process.\
\
## Final product decision\
\
Build a server-powered, bilingual document toolbox focused on privacy protection, accounting-aware extraction, financial validation and AI-ready formatting.\
\
Use server-side processing to support more capable OCR, larger files and complex document layouts. Keep the user experience as simple as iLovePDF, provide a useful free tier, and monetize advanced workflows that save professionals measurable time.\
\
The product's promise is not that files never leave the user's device. It is that documents are processed securely, sensitive information is minimized before AI use, and users retain clear control over how their data is handled.}