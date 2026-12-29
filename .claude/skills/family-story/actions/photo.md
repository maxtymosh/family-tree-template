# Attach a photograph

Use only the supplied image and explicit identifications. Check the file's pixel dimensions.
Keep the original untouched. Put a copy under private/viewer/media/ using a unique filename.
Example for two people in a 1200 by 800 image:

`python3 scripts/family.py photo P-0001 P-0002 --front media/group.jpg --size 1200 800 --title "Родина"`

Use --back for a matching reverse side of the same size. Check the returned photo ID, both
people and the captions. Never identify a face by guessing or send a file to an external service.
