$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force datasets\raw\gnnet2021 | Out-Null
$files = @(
  @{Name='training.zip'; Url='https://bnn.upc.edu/download/ch21-training-dataset/'},
  @{Name='validation.zip'; Url='https://bnn.upc.edu/download/ch21-validation-dataset/'},
  @{Name='test.zip'; Url='https://bnn.upc.edu/download/ch21-test-dataset/'}
)
foreach ($f in $files) {
  $dest = Join-Path 'datasets\raw\gnnet2021' $f.Name
  if (!(Test-Path $dest)) { Invoke-WebRequest -Uri $f.Url -OutFile $dest }
  Write-Host "Downloaded $dest. Verify archive contents and the MD5 published at https://bnn.upc.edu/challenge/gnnet2021/dataset/ before use."
}
