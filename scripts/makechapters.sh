#!/usr/bin/sh

#Adjust the path to point to the location of the python script or it won't run correctly.
SCRIPTPATH="/path/to/automated_chapter_version_v1.3.py"
python "$SCRIPTPATH" "$1"

#Add a pause in the event an error is triggered so the user can debug the problem instead of closing immediately.
read -s -n 1 -p "Press any key to continue . . ."
