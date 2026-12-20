param([string]$Take='Take1',[string]$Tag='Main')
$ErrorActionPreference='Stop'
$bin='C:/Users/allan/AppData/Local/Programs/Python/Python311/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
$src="$env:T8_JOB/Frames/$Take"
$out=$env:CAM8
$log=Get-Content "$src/run.txt" -Raw
foreach($action in 'Seat','Bed'){
    $video="$out/T8_${action}_$Tag"
    $size=(Get-Item "$src/$action.bgra").Length
    $n=[int]($size/(1600*900*4))
        $settled=[regex]::Matches($log,"$action state=0 frame=(\d+)")
    $fullyExited=($settled.Count -ge 2 -and $n -gt (12+[int]$settled[$settled.Count-1].Groups[1].Value))
    if($size -ne $n*1600*900*4 -or !$fullyExited -or !$log.Contains("$action state=3") -or !$log.Contains("$action state=4")){throw "Incomplete action $action"}
    $idle=[int]([regex]::Match($log,"$action state=3 frame=(\d+)").Groups[1].Value)
    $still=($idle+30)/30
    & $bin -nostdin -loglevel error -y -f rawvideo -pixel_format bgra -video_size 1600x900 -framerate 30 -i "$src/$action.bgra" -an -vf 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p' -color_primaries bt709 -colorspace bt709 -color_trc bt709 -c:v libx264 -threads 6 -crf 16 -preset fast -movflags +faststart "$video.mp4"
    if($LASTEXITCODE){throw "video encode failed"}
    & $bin -nostdin -loglevel error -y -i "$video.mp4" -filter_complex 'fps=15,scale=800:450:flags=lanczos,split[v][s];[v]palettegen=max_colors=240:stats_mode=diff[p];[s][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle' -loop 0 "$video.gif"
    if($LASTEXITCODE){throw "gif encode failed"}
    & $bin -nostdin -loglevel error -y -i "$video.mp4" -vf "select='eq(n,8)+eq(n,49)+eq(n,78)+eq(n,102)+eq(n,142)+eq(n,$($idle+28))+eq(n,$($idle+91))+eq(n,$($n-85))+eq(n,$($n-8))',scale=480:270,tile=3x3" -frames:v 1 "$src/$action-samples.jpg"
    if($LASTEXITCODE){throw 'preview error'}
    & $bin -nostdin -loglevel error -y -ss $still -i "$video.mp4" -frames:v 1 "$video.png"
    Write-Output "$action $n frames"
}
