import csv
import re

input_file = r"C:\Users\LINDSET\Downloads\pi-33 feature team.csv"


def convert_list_markers(text):
    """Convert Jira wiki list markers (#, *, ##, #*, etc.) to bullet lists with indentation."""
    lines = text.split('\n')
    result = []
    for line in lines:
        # Match lines starting with combinations of # and * (Jira wiki list markers)
        m = re.match(r'^([#*]+)\s*(.*)', line)
        if m:
            depth = len(m.group(1)) - 1  # depth 0 for single marker
            content = m.group(2)
            indent = '    ' * depth
            result.append(f'{indent}• {content}')
        else:
            result.append(line)
    return '\n'.join(result)


with open(input_file, 'r', encoding='utf-8') as f:
    reader = csv.reader(f)
    rows = list(reader)

header = rows[0]
desc_idx = header.index('description')
ac_idx = header.index('customfield_12218')

print(f"description col: {desc_idx}, customfield_12218 col: {ac_idx}")

changed = 0
for i, row in enumerate(rows[1:], start=1):
    if len(row) <= desc_idx:
        continue
    desc = row[desc_idx]
    if 'h2. Acceptance Criteria' in desc:
        parts = desc.split('h2. Acceptance Criteria', 1)
        new_desc = parts[0].rstrip('\n ')
        ac_text = parts[1].lstrip('\n ')
        ac_text = convert_list_markers(ac_text)
        row[desc_idx] = new_desc
        row[ac_idx] = ac_text
        changed += 1
        print(f"  Row {i}: {row[0]} - moved AC")

print(f"\nTotal changed: {changed}")

with open(input_file, 'w', encoding='utf-8', newline='') as f:
    writer = csv.writer(f)
    writer.writerows(rows)

print("Done.")
