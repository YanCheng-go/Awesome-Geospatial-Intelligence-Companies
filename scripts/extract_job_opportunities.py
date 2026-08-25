#!/usr/bin/env python3
"""Extract company and job opportunity links from README.md."""

import argparse
import csv
import json
import re
import sys
from io import StringIO
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request, urlopen

COMPANY_RE = re.compile(
    r"^\s*[-*]\s+\*\*\[(?P<name>[^\]]+)\]\((?P<url>https?://[^\s)]+)\)\*\*"
)
HEADING_RE = re.compile(r"^#{2,3}\s+(?P<text>.+?)\s*$")
JOB_LINK_RE = re.compile(
    r"<a[^>]+href=\"(?P<url>https?://[^\"]+)\"[^>]*>(?P<text>[^<]+)</a>",
    re.IGNORECASE,
)
CAREER_PATHS = ("/careers", "/jobs", "/careers/jobs", "/about/careers")
SKIP_JOB_TEXT = ("privacy", "terms", "home", "log in", "sign in", "contact")

def clean_text(value):
    return re.sub(r"\*+", "", value).strip()

def extract_companies(markdown):
    companies = []
    section = ""
    subsection = ""
    for line in markdown.splitlines():
        heading = HEADING_RE.match(line)
        if heading:
            level = len(line.split()[0])
            text = clean_text(heading.group("text"))
            if level == 2:
                section = text
                subsection = ""
            else:
                subsection = text
            continue
        company = COMPANY_RE.match(line)
        if company:
            companies.append({
                "name": clean_text(company.group("name")),
                "url": company.group("url"),
                "section": section,
                "subsection": subsection,
            })
    return companies

def fetch(url, timeout):
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "ignore")

def extract_jobs(company, timeout):
    base = company["url"].rstrip("/")
    jobs = []
    for path in CAREER_PATHS:
        try:
            html = fetch(urljoin(base, path), timeout)
        except Exception:
            continue
        for match in JOB_LINK_RE.finditer(html):
            title = clean_text(match.group("text"))
            if len(title) > 3 and not title.lower().startswith(SKIP_JOB_TEXT):
                jobs.append({"title": title, "url": match.group("url")})
        if jobs:
            break
    return jobs

def main():
    parser = argparse.ArgumentParser(description="Extract company opportunities from README.md")
    parser.add_argument("--input", default="README.md")
    parser.add_argument("--output")
    parser.add_argument("--format", choices=("csv", "json"), default="json")
    parser.add_argument("--jobs", action="store_true", help="Fetch likely career pages and extract job links")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()

    markdown = Path(args.input).read_text(encoding="utf-8")
    companies = extract_companies(markdown)
    if args.jobs:
        for company in companies:
            company["jobs"] = extract_jobs(company, args.timeout)

    if args.format == "csv":
        fields = ["name", "url", "section", "subsection"]
        if args.jobs:
            fields.append("jobs")
        buffer = StringIO()
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        for company in companies:
            row = {key: company.get(key, "") for key in fields}
            if args.jobs:
                row["jobs"] = "; ".join(f"{job['title']}|{job['url']}" for job in company.get("jobs", []))
            writer.writerow(row)
        output_text = buffer.getvalue().rstrip("\n")
    else:
        output_text = json.dumps(companies, indent=2)

    if args.output:
        Path(args.output).write_text(output_text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(output_text + "\n")

if __name__ == "__main__":
    main()
