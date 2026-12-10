# Third-party notices

The [project license](LICENSE.txt) covers Dylan Smeak’s original contributions. The materials listed here retain their own terms.

## Files distributed with the project

### Common-password list

The app uses `accounts/data/100k-most-used-passwords-NCSC.txt` to reject commonly used passwords. The UK National Cyber Security Centre (NCSC) published the list in 2019 using data from Troy Hunt’s Have I Been Pwned. Hunt described the downloadable Pwned Passwords data as freely reusable. [NCSC announcement](https://www.ncsc.gov.uk/news/most-hacked-passwords-revealed-as-uk-cyber-survey-exposes-gaps-in-online-security) · [Troy Hunt’s reuse statement](https://www.troyhunt.com/pwned-passwords-in-practice-real-world-examples-of-blocking-the-worst-passwords/)

Dylan Smeak obtained the bundled file from Daniel Miessler’s SecLists repository on GitHub. It matches the linked revision byte for byte. [SecLists repository](https://github.com/danielmiessler/SecLists/tree/master) · [Matching file revision](https://github.com/danielmiessler/SecLists/blob/1a7bb9127eca9e6ff2fc0301c597fe6e16a0cb56/Passwords/Common-Credentials/100k-most-used-passwords-NCSC.txt)

SecLists restored the text encoding from an archived NCSC copy and removed duplicate lines. The SecLists MIT notice below covers its contributions. [Source and encoding history](https://github.com/danielmiessler/SecLists/commit/20511c16196d06aa3422fc55e20cb9205a07587f) · [Removal of duplicates](https://github.com/danielmiessler/SecLists/commit/1a7bb9127eca9e6ff2fc0301c597fe6e16a0cb56)

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). NCSC’s website terms cover its Crown copyright material and exclude third-party rights. The data file carries no separate license statement. [NCSC terms of use](https://www.ncsc.gov.uk/section/about-this-website/terms-and-conditions) · [Project record](docs/PASSWORD_POLICY.md#bundled-password-blocklist)

### Django project templates

Portions of `manage.py` and the configuration files under `configFiles/` come from Django’s project templates. The Django BSD notice below applies to those portions. [Django project templates](https://github.com/django/django/tree/6.0.4/django/conf/project_template)

### Domino’s branding

The Domino’s name and branding belong to their respective owners. Any permission to use those marks comes from the applicable owners or law.

## Dependencies installed through pip

The following packages are installed from [requirements.txt](requirements.txt) and [requirements-dev.txt](requirements-dev.txt). Each distribution includes its own license notices. Further dependencies installed by pip carry their own terms.

| Package | Use in this project | Package license |
| --- | --- | --- |
| [Django 6.0.4](https://pypi.org/project/Django/6.0.4/) | Web framework | BSD-3-Clause |
| [ReportLab 5.0.1](https://pypi.org/project/reportlab/5.0.1/) | Generates schedule PDFs | Three-clause BSD, ReportLab Inc. |
| [asgiref 3.11.1](https://pypi.org/project/asgiref/3.11.1/) | Async support for Django | BSD-3-Clause |
| [sqlparse 0.5.5](https://pypi.org/project/sqlparse/0.5.5/) | SQL parsing for Django | BSD-3-Clause |
| [tzdata 2026.1](https://pypi.org/project/tzdata/2026.1/) | Supplies IANA time zone data | Apache-2.0 for the Python distribution |
| [pypdf 6.19.0](https://pypi.org/project/pypdf/6.19.0/) | Development only, for PDF verification | BSD-3-Clause |
| [PyMuPDF 1.28.2](https://pypi.org/project/PyMuPDF/1.28.2/) | Development only, for PDF verification | GNU AGPL v3 or an Artifex commercial license |

## License notices for bundled material

### SecLists

[Upstream MIT license](https://github.com/danielmiessler/SecLists/blob/1a7bb9127eca9e6ff2fc0301c597fe6e16a0cb56/LICENSE)

```text
MIT License

Copyright (c) 2018 Daniel Miessler

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Django

[Upstream BSD license](https://github.com/django/django/blob/6.0.4/LICENSE)

```text
Copyright (c) Django Software Foundation and individual contributors.
All rights reserved.

Redistribution and use in source and binary forms, with or without modification,
are permitted provided that the following conditions are met:

    1. Redistributions of source code must retain the above copyright notice,
       this list of conditions and the following disclaimer.

    2. Redistributions in binary form must reproduce the above copyright
       notice, this list of conditions and the following disclaimer in the
       documentation and/or other materials provided with the distribution.

    3. Neither the name of Django nor the names of its contributors may be used
       to endorse or promote products derived from this software without
       specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR
ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
(INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON
ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
