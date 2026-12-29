"""Preview: python3 docuflow_zephyr.py
Zephyr Scale Cloud (global endpoint): set ZEPHYR_TOKEN and ZEPHYR_PROJECT
(Jira project key). Run with --publish once to create manual cases.
Check existing cases before retrying. Creation does not execute the cases.
"""
import json
import os
import sys
import urllib.request as http
from urllib.parse import urlsplit


def publish(url, payload, method='POST'):
    if sys.argv[1:] == []:
        print(method, url, json.dumps(payload, indent=2))
        return
    if sys.argv[1:] != ['--publish']:
        sys.exit('Run without flags for preview or use --publish')
    if urlsplit(url).scheme != 'https' or not allowed(urlsplit(url).hostname or ''):
        sys.exit('Check the target environment URL')
    request = http.Request(url, data=json.dumps(payload).encode(), method=method,
                           headers={'Authorization': authorization(), 'Content-Type': 'application/json'})
    # Never forward credentials through redirects.
    opener = http.build_opener(NoRedirect())
    with opener.open(request, timeout=20) as response:
        print(method, response.status, url)


class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def allowed(host):
    return host == 'api.zephyrscale.smartbear.com'


def authorization():
    return 'Bearer ' + os.environ['ZEPHYR_TOKEN']


CASES = [
    ('Invoice', 'Upload a synthetic invoice and compare amount, tax and currency with the PDF.'),
    ('Duplicate', 'Upload identical bytes twice. Verify duplicate detection and no second payable invoice.'),
    ('Missing field', 'Omit the amount. Verify that review is required before approval.'),
    ('Invalid PDF', 'Submit malformed PDF bytes. Expect rejection and no successful export.'),
    ('Review', 'Correct a flagged amount using human validation. Retrieve the record and verify persistence.'),
    ('OCR', 'Process an image-only invoice locally. Compare extracted fields or review flags to the source.'),
    ('Export', 'Compare a validated document against JSON and CSV for matching invoice number and amount.'),
]

if __name__ == '__main__':
    if sys.argv[1:] and not os.getenv('ZEPHYR_PROJECT'):
        sys.exit('Set ZEPHYR_PROJECT')
    for name, goal in CASES:
        publish('https://api.zephyrscale.smartbear.com/v2/testcases', {
            'projectKey': os.getenv('ZEPHYR_PROJECT', 'DEMO'),
            'name': 'DocuFlow - ' + name, 'objective': goal,
            'precondition': 'Use local mode, synthetic PDFs and an isolated test database.'})
