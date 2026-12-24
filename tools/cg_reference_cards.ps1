param([Parameter(Mandatory)][string]$Layout)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root=Split-Path $PSScriptRoot
$spec=Get-Content -Raw -Encoding utf8 $Layout|ConvertFrom-Json
$out=Split-Path (Resolve-Path $Layout).Path
function Save-ReferenceCard($bitmap,$name){
    $path=Join-Path $out $name
    if(Test-Path $path){throw "Already exists: $name"}
    $bitmap.Save($path,[Drawing.Imaging.ImageFormat]::Png)
}
# Draw a coordinate diagram. No pixels from the original blocking reference enter the diagram.
$b=[Drawing.Bitmap]::new(960,540)
$g=[Drawing.Graphics]::FromImage($b)
$g.SmoothingMode='AntiAlias'
$g.Clear([Drawing.Color]::WhiteSmoke)
foreach($part in $spec.layers){
    $color=[Drawing.ColorTranslator]::FromHtml($part.color)
    $brush=[Drawing.SolidBrush]::new($color)
    if($part.ellipse){
        $x,$y,$w,$h,$angle=$part.ellipse
        $g.TranslateTransform($x,$y)
        $g.RotateTransform($angle)
        $g.FillEllipse($brush,[int](-$w/2),[int](-$h/2),[int]$w,[int]$h)
        $g.ResetTransform()
    }else{
        $pen=[Drawing.Pen]::new($color,[float]$part.width)
        $pen.StartCap='Round';$pen.EndCap='Round';$pen.LineJoin='Round'
        $pts=[Drawing.Point[]]@($part.points|ForEach-Object {[Drawing.Point]::new([int]$_[0],[int]$_[1])})
        $g.DrawLines($pen,$pts)
        $pen.Dispose()
    }
    $brush.Dispose()
}
Save-ReferenceCard $b 'blocking.png'
$g.Dispose();$b.Dispose()
# Reference atlas, 1:1 samples from the style master, with no face or pose.
$m=[Drawing.Image]::FromFile((Join-Path $root $spec.style))
$b=[Drawing.Bitmap]::new(720,360)
$g=[Drawing.Graphics]::FromImage($b)
$g.Clear([Drawing.Color]::WhiteSmoke)
$i=0
foreach($tile in $spec.samples){
    $x,$y=$tile
    $g.DrawImage($m,[Drawing.Rectangle]::new([int](240*($i%3)+4),[int](180*[math]::Floor($i/3)+4),232,172),[Drawing.Rectangle]::new([int]$x,[int]$y,232,172),[Drawing.GraphicsUnit]::Pixel)
    $i++
}
Save-ReferenceCard $b 'materials.png'
$m.Dispose();$g.Dispose();$b.Dispose()
