param([Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
foreach ($dir in Get-ChildItem -LiteralPath $Folder -Directory) {
    if (-not (Test-Path (Join-Path $dir.FullName 'anchors.json'))) {continue}
    $pairs = Get-Content (Join-Path $dir.FullName 'anchors.json') -Raw | ConvertFrom-Json -NoEnumerate
    $chart = [Drawing.Bitmap]::new(640, 270*$pairs.Count)
    $graphics = [Drawing.Graphics]::FromImage($chart)
    try {
        $graphics.Clear([Drawing.Color]::DimGray)
        for ($i=0; $i -lt $pairs.Count; $i++) {
            for ($j=0; $j -lt 2; $j++) {
                $name = if ($j) {'image.png'} else {"face$i.png"}
                $im = [Drawing.Image]::FromFile((Join-Path $dir.FullName $name))
                try {
                    $a,$b,$c,$d = $pairs[$i][$j]
                    $scale = if ($j) {1} else {$im.Width/240}
                    $dx = $c-$a
                    $dy = $d-$b
                    # Order by upright face, so inverted portraits can rotate 180 degrees.
                    if ($dx -eq 0 -and $dy -eq 0) {throw 'Invalid eye anchors'}
                    $k = 108/([math]::Sqrt($dx*$dx+$dy*$dy)*$scale)
                    $graphics.SetClip([Drawing.Rectangle]::new(320*$j,270*$i,320,270))
                    $graphics.TranslateTransform((320*$j+160),(270*$i+104))
                    $graphics.RotateTransform((-180*[math]::Atan2($dy,$dx)/[math]::PI))
                    $graphics.ScaleTransform($k,$k)
                    $graphics.TranslateTransform((-$scale*($a+$c)/2),(-$scale*($b+$d)/2))
                    $graphics.DrawImage($im,0,0,$im.Width,$im.Height)
                } finally {
                    $graphics.ResetTransform()
                    $graphics.ResetClip()
                    $im.Dispose()
                }
            }
        }
        $chart.Save((Join-Path $dir.FullName 'eyes.png'),[Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $graphics.Dispose()
        $chart.Dispose()
    }
}
