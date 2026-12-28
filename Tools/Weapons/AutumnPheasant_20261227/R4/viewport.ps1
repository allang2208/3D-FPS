$ErrorActionPreference='Stop'
$project = (Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$w = Join-Path $project 'Work/AutumnPheasant_20261227/R4'
$blend = Join-Path $w 'Master/AutumnPheasant.blend'
if (!(Test-Path -LiteralPath $blend)) {throw 'Missing editable master'}
$exe='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'
$env:BLENDER_USER_CONFIG=Join-Path $w 'CaptureConfig'
$argv=@('--factory-startup','--disable-autoexec','-p','80','70','1920','1080',"$blend",'-P',"$PSScriptRoot/capture.py")
$app=Start-Process -FilePath $exe -ArgumentList $argv -WindowStyle Hidden -PassThru -RedirectStandardOutput "$w/viewport.log" -RedirectStandardError "$w/viewport_err.log"
if (!$app.WaitForExit(85000)){throw "Viewport not finished, our process ID $($app.Id)"}
Get-Content -LiteralPath "$w/viewport.log" -Tail 10
Get-ChildItem -Path "$w/Review/Blender*.png" | Select-Object Name,Length
