<?php
/**
 * Plugin Name:     Connor Test
 * Plugin URI:      N/A
 * Description:     PLUGIN DESCRIPTION HERE
 * Author:          YOUR NAME HERE
 * Author URI:      N/A
 * Text Domain:     connor-test
 * Domain Path:     /languages
 * Version:         0.1.0
 *
 * @package         Connor_Test
 */


// Block anything trying to directly access the file
if (!defined('ABSPATH')) {
    exit; 
}

global $wpdb;

function pmn_greeting_shortcode() {
    return '<p>Welcome to the custom wp plugin!</p>';
}
add_shortcode( 'custom_greeting', 'pmn_greeting_shortcode' );

