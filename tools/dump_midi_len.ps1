$path = 'C:\Users\bin\Doubao\chats\2026-12-23\new-chat\LangtuT98\windows\PocketGuitar\samples\little-star.mid'
$b = [System.IO.File]::ReadAllBytes($path)
$pos = 0
function U32($o) { return ([int]$b[$o] -shl 24) -bor ([int]$b[$o+1] -shl 16) -bor ([int]$b[$o+2] -shl 8) -bor [int]$b[$o+3] }
function U16($o) { return ([int]$b[$o] -shl 8) -bor [int]$b[$o+1] }
"文件长度 = $($b.Length)"
while ($pos -lt $b.Length) {
  $id = [System.Text.Encoding]::ASCII.GetString($b, $pos, 4)
  $len = U32 ($pos + 4)
  "块 $id 长度 $len 偏移 $pos"
  if ($id -eq 'MTrk') {
    $end = $pos + 8 + $len
    $p = $pos + 8
    $tick = 0; $rs = 0; $usPerQuarter = 500000
    $notes = @(); $on = @{}
    while ($p -lt $end) {
      $delta = 0; $shift = 0
      do { $d = $b[$p]; $p++; $delta = ($delta -shl 7) -bor ($d -band 0x7F); $shift += 7 } while ($d -band 0x80)
      $tick += $delta
      $st = $b[$p]
      if (($st -band 0x80) -eq 0) { $st = $rs } else { $p++; if (($st -band 0xF0) -ne 0xF0) { $rs = $st } }
      $hi = $st -band 0xF0
      if ($hi -eq 0x90 -or $hi -eq 0x80) {
        $n = $b[$p]; $v = $b[$p+1]; $p += 2
        if ($hi -eq 0x90 -and $v -gt 0) { $on[$n] = $tick; $notes += [pscustomobject]@{ n=$n; t0=$tick; t1=-1 } }
        elseif ($hi -eq 0x80 -or $v -eq 0) { if ($on.ContainsKey($n)) { $last = $notes | Where-Object { $_.n -eq $n -and $_.t1 -lt 0 } | Select-Object -Last 1; if ($last) { $last.t1 = $tick }; $on.Remove($n) } }
      }
      elseif ($hi -eq 0xC0 -or $hi -eq 0xD0) { $p += 1 }
      elseif ($hi -eq 0xB0 -or $hi -eq 0xE0) { $p += 2 }
      elseif ($hi -eq 0xF0) {
        if ($st -eq 0xFF) { $type = $b[$p]; $p++; $l = 0; do { $d2 = $b[$p]; $p++; $l = ($l -shl 7) -bor ($d2 -band 0x7F) } while ($d2 -band 0x80); if ($type -eq 0x51) { $usPerQuarter = ([int]$b[$p] -shl 16) -bor ([int]$b[$p+1] -shl 8) -bor [int]$b[$p+2] }; $p += $l }
        else { $l = 0; do { $d2 = $b[$p]; $p++; $l = ($l -shl 7) -bor ($d2 -band 0x7F) } while ($d2 -band 0x80); $p += $l }
      }
      else { $p += 2 }
    }
    $div = U16 12
    $msPerTick = $usPerQuarter / 1000.0 / $div
    "division=$div  每个tick约 $([math]::Round($msPerTick,3)) ms  最后tick=$tick  全长约 $([math]::Round($tick*$msPerTick,0)) ms"
    "音符数=$($notes.Count)"
    $notes | Select-Object -First 6 | ForEach-Object { "  音 $($_.n) 起 $([math]::Round($_.t0*$msPerTick,0))ms 止 $([math]::Round($_.t1*$msPerTick,0))ms" }
    $notes | Select-Object -Last 3 | ForEach-Object { "  音 $($_.n) 起 $([math]::Round($_.t0*$msPerTick,0))ms 止 $([math]::Round($_.t1*$msPerTick,0))ms" }
  }
  $pos = $pos + 8 + $len
}
