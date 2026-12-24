param([Parameter(Mandatory)][string]$Folder,[Parameter(Mandatory)][string]$Data)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$key=Get-Content (Join-Path $Folder 'key.json') -Raw -Encoding utf8|ConvertFrom-Json
$font=[Drawing.Font]::new('Arial',9)
$grid=[Drawing.Pen]::new([Drawing.Color]::FromArgb(96,255,255,255),1)
$dark=[Drawing.Pen]::new([Drawing.Color]::FromArgb(120,0,0,0),1)
foreach($group in 'upper','core'){
    $dst=Join-Path $Folder ($group+'-geo')
    New-Item -ItemType Directory -Path $dst |Out-Null
    foreach($item in $key.maps.$group.psobject.Properties){
        $f=$item.Name+'.png'
        $people=Get-Content (Join-Path $Data ($item.Value+'.json')) -Raw -Encoding utf8|ConvertFrom-Json -NoEnumerate
        $img=[Drawing.Image]::FromFile((Join-Path $Folder "$group/$f"))
        $out=[Drawing.Bitmap]::new(1000,646)
        $g=[Drawing.Graphics]::FromImage($out)
        try {
            $g.Clear([Drawing.Color]::FromArgb(22,24,28))
            $g.TranslateTransform(34,20)
            $g.DrawImage($img,0,0,960,540)
            for($i=0;$i -lt 960;$i+=60){
                $g.DrawLine($grid,$i,0,$i,539)
                $g.DrawString("$i",$font,[Drawing.Brushes]::White,($i-8),-17)
            }
            for($i=0;$i -lt 540;$i+=60){
                $g.DrawLine($grid,0,$i,959,$i)
                $g.DrawString("$i",$font,[Drawing.Brushes]::White,-31,($i-7))
            }
            $n=0
            foreach($person in $people){
                $color=@('Cyan','Yellow','Lime')[$n]
                $pen=[Drawing.Pen]::new([Drawing.Color]::FromName($color),2)
                $brush=[Drawing.SolidBrush]::new($pen.Color)
                $p=$person.points
                $edges=@('5-6','5-11','6-12','11-12','11-13','13-15','12-14','14-16','5-7','7-9','6-8','8-10')
                if($group -eq 'upper'){
                    foreach($base in 17,38){
                        foreach($finger in 1,5,9,13,17){
                            $prev=$base
                            foreach($j in 0..3){
                                $tip=$base+$finger+$j
                                $edges+="$prev-$tip"
                                $prev=$tip
                            }
                        }
                    }
                }
                foreach($edge in $edges){
                    $a,$b=$edge.Split('-')
                    $u=$p.$a
                    $v=$p.$b
                    if($u -and $v){$g.DrawLine($pen,[int]$u[0],[int]$u[1],[int]$v[0],[int]$v[1])}
                }
                foreach($j in 5..16){
                    $u=$p."$j"
                    if($u){$g.FillEllipse($brush,([int]$u[0]-4),([int]$u[1]-4),8,8)}
                }
                $line="P$($n+1) "
                foreach($m in $person.measurements.psobject.Properties){
                    $v=$m.Value
                    if($m.Name -eq 'axis'){$line+=" shoulders/hips=$($v.shoulders)/$($v.hips) dx,dy=$($v.delta -join ',')"}
                    elseif($m.Name.EndsWith('hand')){$line+=" $($m.Name) thumb-index/pinky=$($v.thumb_to_index_pinky -join '/')"}
                    else{$line+=" $($m.Name) length=$($v.length -join '/') width=$($v.width -join '/')"}
                }
                $g.DrawString($line,$font,$brush,0,(544+20*$n))
                $pen.Dispose()
                $brush.Dispose()
                $n++
            }
            $out.Save((Join-Path $dst $f),[Drawing.Imaging.ImageFormat]::Png)
        }finally{$g.Dispose();$out.Dispose();$img.Dispose()}
    }
}
$grid.Dispose();$dark.Dispose();$font.Dispose()
