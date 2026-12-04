"""Refresh public profile metrics and contribution art."""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
LOGIN = "SrKitKat"
API = "https://api.github.com"
INK, MUTED, ACCENT = "#f0ecff", "#bfb3d3", "#c084fc"
HEAT = ["#222033", "#35235b", "#583696", "#854be7", "#c084fc"]


def get(url, query=None):
    headers = {"User-Agent": "SrKitKat-profile-assets"}
    token = os.environ.get("GH_TOKEN")
    if token and url.startswith(API + "/"):
        headers["Authorization"] = "Bearer " + token
    body = json.dumps({"query": query}).encode() if query else None
    if body:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(request, timeout=25) as response:
        raw = response.read().decode()
        return json.loads(raw) if url.startswith(API + "/") else raw


def calendar():
    if os.environ.get("GH_TOKEN"):
        try:
            query = """
            query {
              user(login: "SrKitKat") {
                contributionsCollection {
                  totalPullRequestContributions
                  contributionCalendar {
                    weeks { contributionDays { date contributionCount contributionLevel } }
                  }
                }
              }
            }
            """
            collection = get(API + "/graphql", query)["data"]["user"]["contributionsCollection"]
            levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
            days = [
                (day["date"], day["contributionCount"], levels.index(day["contributionLevel"]))
                for week in collection["contributionCalendar"]["weeks"]
                for day in week["contributionDays"]
            ]
            if days:
                return sorted(days), collection["totalPullRequestContributions"]
        except (urllib.error.HTTPError, KeyError, TypeError):
            pass
    # GitHub serves the same public calendar to signed-out visitors.
    page = get(f"https://github.com/users/{LOGIN}/contributions")
    tips = dict(re.findall(r'<tool-tip\b[^>]*\bfor="([^"]+)"[^>]*>\s*(No|[\d,]+) contributions? on', page))
    days = []
    for date, key, level in re.findall(r'data-date="([\d-]+)"\s+id="([^"]+)"\s+data-level="([0-4])"', page):
        raw = tips[key]
        days.append((date, 0 if raw == "No" else int(raw.replace(",", "")), int(level)))
    if len(days) < 300:
        raise ValueError("Incomplete public contribution calendar")
    return sorted(days), None


def fetch():
    user = get(f"{API}/users/{LOGIN}")
    repos = []
    for page in range(1, 101):
        batch = get(f"{API}/users/{LOGIN}/repos?per_page=100&page={page}")
        repos.extend(repo for repo in batch if not repo["private"] and not repo["fork"])
        if len(batch) < 100:
            break
    if not os.environ.get("GH_TOKEN"):
        raise RuntimeError("GH_TOKEN is required for private language statistics")
    language_repos = []
    for page in range(1, 101):
        batch = get(f"{API}/user/repos?visibility=all&affiliation=owner&per_page=100&page={page}")
        language_repos.extend(repo for repo in batch if not repo["fork"] and repo["owner"]["login"].lower() == LOGIN.lower())
        if len(batch) < 100:
            break
    languages = {}
    for repo in language_repos:
        for name, count in get(repo["languages_url"]).items():
            languages[name] = languages.get(name, 0) + count
    days, pulls = calendar()
    return dict(repos=user["public_repos"], followers=user["followers"], following=user["following"],
                stars=sum(repo["stargazers_count"] for repo in repos), languages=languages, days=days,
                pulls=pulls)
