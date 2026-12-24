param([Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$key=Get-Content (Join-Path $Folder 'key.json') -Raw -Encoding utf8 |ConvertFrom-Json
$boxes=Get-Content (Join-Path $Folder 'boxes.json') -Raw -Encoding utf8 |ConvertFrom-Json
foreach($group in 'upper','core'){
    $dst=Join-Path $Folder ($group+'-detail')
    New-Item -ItemType Directory -Path $dst -Force |Out-Null
    foreach($item in $key.maps.$group.psobject.Properties){
        $f=$item.Name+'.png'
        $src=Join-Path $Folder "$group/$f"
        $name=$key.answers.($item.Value).file
        $x,$y,$w,$h=$boxes.$name.$group
        if($x -lt 0 -or $y -lt 0 -or $w -lt 1 -or $h -lt 1 -or ($x+$w) -gt 960 -or ($y+$h) -gt 540){throw $name}
        $img=[Drawing.Image]::FromFile($src)
        $out=[Drawing.Bitmap]::new([int](2*$w),[int](2*$h))
        $g=[Drawing.Graphics]::FromImage($out)
        try {
            $g.DrawImage($img,[Drawing.Rectangle]::new(0,0,2*$w,2*$h),[Drawing.Rectangle]::new($x,$y,$w,$h),[Drawing.GraphicsUnit]::Pixel)
            $out.Save((Join-Path $dst $f),[Drawing.Imaging.ImageFormat]::Png)
        }finally{$g.Dispose();$out.Dispose();$img.Dispose()}
    }
}
