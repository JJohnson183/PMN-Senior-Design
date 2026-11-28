<?php
/**
 * Plugin Name: PMN Calendar Test
 * Description: Very simple calendar with hardcoded meetings.
 * Version: 0.1
 */

// Don't let anyone run this file directly
if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

// Fake meeting data
function pmn_test_get_meetings() {
    return array(
        array( 'date' => date( 'Y-m-05' ), 'time' => '6:00 PM', 'title' => 'City Commission',  'location' => 'City Hall' ),
        array( 'date' => date( 'Y-m-12' ), 'time' => '7:00 PM', 'title' => 'County Board',     'location' => 'County Building' ),
        array( 'date' => date( 'Y-m-12' ), 'time' => '5:30 PM', 'title' => 'Planning Meeting', 'location' => 'Room 2' ),
        array( 'date' => date( 'Y-m-20' ), 'time' => '6:30 PM', 'title' => 'Parks Committee',  'location' => 'Online' ),
    );
}

// HTML for the calendar.
function pmn_test_render_calendar() {
    $year        = (int) date( 'Y' );
    $month       = (int) date( 'n' );
    $days        = (int) date( 't', strtotime( "$year-$month-01" ) );
    $first_dow   = (int) date( 'w', strtotime( "$year-$month-01" ) ); // 0 = Sunday
    $meetings    = pmn_test_get_meetings();

    $html  = '<h3>' . esc_html( date( 'F Y' ) ) . '</h3>';
    $html .= '<table border="1" cellpadding="6" style="border-collapse:collapse;width:100%;">';
    $html .= '<tr><th>Sun</th><th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th></tr><tr>';

    // Empty cells before the 1st of the month.
    for ( $i = 0; $i < $first_dow; $i++ ) {
        $html .= '<td></td>';
    }

    for ( $day = 1; $day <= $days; $day++ ) {
        $date  = sprintf( '%04d-%02d-%02d', $year, $month, $day );
        $html .= '<td valign="top"><strong>' . $day . '</strong>';

        foreach ( $meetings as $m ) {
            if ( $m['date'] === $date ) {
                $html .= '<div style="font-size:12px;">'
                       . esc_html( $m['time'] . ' - ' . $m['title'] . ' (' . $m['location'] . ')' )
                       . '</div>';
            }
        }

        $html .= '</td>';

        // Start a new row after Saturday.
        if ( ( $day + $first_dow ) % 7 === 0 && $day < $days ) {
            $html .= '</tr><tr>';
        }
    }

    $html .= '</tr></table>';
    return $html;
}

// Register the shortcode: [pmn_calendar]
add_shortcode( 'pmn_calendar', 'pmn_test_render_calendar' );