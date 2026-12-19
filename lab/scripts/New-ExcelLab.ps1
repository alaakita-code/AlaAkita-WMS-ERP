# Generate a private macro-enabled workbook. Never change Excel trust settings.
param([string]$Current="data/current.csv",[string]$History="data/history.csv",[Parameter(Mandatory=$true)][string]$Output,[string]$Python="python")
$ErrorActionPreference="Stop"
$root=Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$full=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Output)
if ([IO.Path]::GetExtension($full) -ne ".xlsm" -or (Test-Path -LiteralPath $full)){throw "Use a new .xlsm path."}
$stage=[IO.Path]::Combine([IO.Path]::GetTempPath(),[Guid]::NewGuid().ToString()+".json")
$excel=$null;$book=$null
try {
 & $Python "$root\excel_bridge.py" stage $Current $History $stage
 if ($LASTEXITCODE -ne 0){throw "Stage HOLD"}
 $d=Get-Content -LiteralPath $stage -Raw -Encoding UTF8 | ConvertFrom-Json
 $excel=New-Object -ComObject Excel.Application
 $excel.Visible=$false
 $book=$excel.Workbooks.Add()
 $cur=$book.Worksheets.Item(1);$cur.Name="Current"
 $hist=$book.Worksheets.Add();$hist.Name="History"
 foreach ($name in @("Current","History")){
   $ws=$book.Worksheets.Item($name)
   $ws.Range("A:F").NumberFormat="@"
   $ws.Range("A:F").ColumnWidth=20
   for($j=0;$j -lt 6;$j++){$ws.Cells.Item(1,$j+1).Value2=[string]$d.header[$j]}
   $ws.Range("A1:F1").Font.Bold=$true
   $rows=$d.current
   if($name -eq "History"){$rows=$d.history}
   for($i=0;$i -lt $rows.Count;$i++){
     for($j=0;$j -lt 6;$j++){$ws.Cells.Item($i+2,$j+1).Value2="'"+[string]$rows[$i][$j]}
   }
 }
 # Import is allowed only if trusted access is already enabled by the user.
 $imported=$false
 try { $null=$book.VBProject.VBComponents.Import("$root\vba\PrepareQueue.bas");$imported=$true } catch { Write-Warning "VBA import unavailable. Import PrepareQueue.bas manually via Alt+F11; do not change global trust policies." }
 $book.SaveAs($full,52)
 if(-not $imported){Write-Output "HOLD: workbook saved; manual module import required: $full";exit 2}
 Write-Output "CREATED: $full"
} finally {
 if($book){try{$book.Close($false)}catch{}}
 if($excel){try{$excel.Quit()}catch{}}
 if(Test-Path -LiteralPath $stage){Remove-Item -LiteralPath $stage -Force}
}
