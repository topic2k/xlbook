<?php
/**
 * list.php - Simple directory listing script for ATLogger Update Archive.
 * Returns a JSON array of all setup files found in the current directory.
 */
header('Content-Type: application/json');
header('Cache-Control: no-cache, must-revalidate');

$files = array();
// Look for files matching the setup pattern
foreach (glob("ATLogger-*-Setup.exe") as $filename) {
    if (is_file($filename)) {
        $files[] = $filename;
    }
}

// Also check for common variants if needed
foreach (glob("ATLogger_*.exe") as $filename) {
    if (is_file($filename) && !in_array($filename, $files)) {
        $files[] = $filename;
    }
}

echo json_encode($files);
?>
