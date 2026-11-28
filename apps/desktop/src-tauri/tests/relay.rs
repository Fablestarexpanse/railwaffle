use desktop_lib::relay;
use std::io::Cursor;

#[test]
fn relays_one_line() {
    let mut output = Vec::new();
    let mut input = Cursor::new(b"{\"id\":\"1\",\"ok\":true}\r\n");
    let response = relay(&mut output, &mut input, "{\"id\":\"1\"}").unwrap();
    assert_eq!(response, "{\"id\":\"1\",\"ok\":true}");
    assert_eq!(output, b"{\"id\":\"1\"}\n");
}

#[test]
fn refuses_multiline_without_writing() {
    for request in ["a\nb", "a\rb"] {
        let mut output = Vec::new();
        let mut input = Cursor::new(b"unused\n");
        assert_eq!(
            relay(&mut output, &mut input, request).unwrap_err(),
            "request must be a single JSON line"
        );
        assert!(output.is_empty());
    }
}

#[test]
fn reports_core_exit_on_eof_or_an_interrupted_reply() {
    for response in [b"".as_slice(), b"{\"ok\":true}".as_slice()] {
        let mut output = Vec::new();
        let mut input = Cursor::new(response);
        assert_eq!(
            relay(&mut output, &mut input, "{}").unwrap_err(),
            "geometry core exited"
        );
    }
}
