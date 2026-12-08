Option Explicit

Dim shell, fileSystem, scriptDirectory, batchPath, command, exitCode
Set shell = CreateObject("WScript.Shell")
Set fileSystem = CreateObject("Scripting.FileSystemObject")

scriptDirectory = fileSystem.GetParentFolderName(WScript.ScriptFullName)
batchPath = fileSystem.BuildPath(scriptDirectory, "sync_once.bat")
shell.CurrentDirectory = scriptDirectory

command = Chr(34) & batchPath & Chr(34)
If WScript.Arguments.Count > 0 Then
    If WScript.Arguments(0) = "whole-repository" Then command = command & " whole-repository"
End If
exitCode = shell.Run(command, 0, True)
WScript.Quit exitCode
