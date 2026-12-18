' PicoDeck stats helper - runs silently (no window).
' Put a copy in your Startup folder (Win+R, shell:startup) to start it with Windows.
Set sh = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
dir = sh.ExpandEnvironmentStrings("%USERPROFILE%") & "\Documents\PicoDeck"
sh.CurrentDirectory = dir
sh.Run "pythonw """ & dir & "\picodeck_stats.py""", 0, False
