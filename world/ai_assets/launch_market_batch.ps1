# Launches tripio.ps1 detached for the medieval-market batch (40 refs, 3000 faces).
$refs = @(
    'fruit_apple', 'fruit_banana', 'fruit_cherry', 'fruit_coconut', 'fruit_grape',
    'fruit_lemon', 'fruit_orange', 'fruit_pineapple', 'fruit_strawberry', 'fruit_watermelon',
    'veg_carrot', 'veg_cabbage', 'veg_garlic', 'veg_onion', 'veg_potato',
    'veg_cucumber', 'veg_radish', 'veg_turnip', 'veg_leek', 'veg_pumpkin',
    'cloth_cloak', 'cloth_tunic', 'cloth_hat', 'cloth_boot', 'cloth_glove',
    'cloth_scarf', 'cloth_dress', 'cloth_robe', 'cloth_belt', 'cloth_mitten',
    'tool_hammer', 'tool_axe', 'tool_handsaw', 'tool_chisel', 'tool_pliers',
    'tool_file', 'tool_awl', 'tool_shovel', 'tool_scissors', 'tool_needle_thread'
)
$refLiteral = ($refs | ForEach-Object { "'$_'" }) -join ','
$cmd = "& 'X:\film-project\world\ai_assets\tripio.ps1' -Refs @($refLiteral) -Faces 3000"
Start-Process powershell -WindowStyle Hidden -ArgumentList @('-NoProfile', '-Command', $cmd)
Write-Output 'launched'
