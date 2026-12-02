# hunkparcel 1.11.0

Added --coverage-template: stdout JSON containing a complete source occurrence summary and an empty reviewed array. The template directly feeds --coverage; partial and full review remain deliberate edits to reviewed. Source identity, text occurrence IDs and metadata-only scope reuse existing coverage semantics. Filtering and rendering modes are rejected so the template cannot silently narrow review scope.

Python 3.10+, standard library only, MIT licensed. The release attachment is the matching hunkparcel.py. Independent diff review required before publication.
