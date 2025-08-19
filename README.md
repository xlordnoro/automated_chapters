# automated_chapters
Contains all the installers and files needed to automate chapters for anime. It's not perfect by design due to the methods used, but will work most of the time without any cleanup required.

# Two installers
The installers folder contains two versions. The full version will install vcdist_x64, the latest stable build of python **(3.13)**, all the necessary pip libraries, and the latest build of ffmpeg. Vcdist_pip_ffmpeg_only will skip installing python for those who already have python installed on their systems. The rest of the installer is identical to the full version.

# Adding makechapters.bat to the system path
I've included an option where users can add the makechapters.bat file to their system path to make it easier for automating the process through the command-line interface. Unlike the ffmpeg path, this isn't hardcoded and needs to be set by the user to match the folder location where they've placed the makechapters.bat file. If that's not something you'd like to mess around with personally, you can place the makechapters.bat file inside the ffmpeg folder and it will load it from there. Just be sure to close any active terminal windows to ensure the path is refreshed completely or it might fail to call makechapters.bat/makechapters.sh.

# Usage
I would strongly encourage users to add makechapters.bat/makechapters.sh to their system paths to make it as painless as possible.

`python automated_chapter_version_v1.3.py``anime_slug` or makechapters.bat/makechapters.sh

The makechapters.bat/makechapters.sh will pass everything automatically including the anime slug provided in the test_command.bat and loop it through every file within the given directory. Otherwise, you'll need to run `python automated_chapter_version_v1.3.py``anime_slug` inside a terminal window. Doing it manually requires automated_chapter_version_v1.3.py to be inside the system path to be called anywhere or it can be placed inside the directory containing all the files to run.

Example: `makechapters haite_kudasai_takamine_san`

August 18, 2025 - v1.0 - Setup the repo along with all the necessary files needed for everything to function properly. 
