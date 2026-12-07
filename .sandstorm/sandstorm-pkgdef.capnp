@0x9da5ae6da508cb33;

using Spk = import "/sandstorm/package.capnp";
# This imports:
#   $SANDSTORM_HOME/latest/usr/include/sandstorm/package.capnp
# Check out that file to see the full, documented package definition format.

const pkgdef :Spk.PackageDefinition = (
  # The package definition. Note that the spk tool looks specifically for the
  # "pkgdef" constant.

  id = "zg35rgdyg87pwxasceq2fy48qqj7wjvj5ue3s7j6d1n9q8cudt7h",
  # Your app ID is actually its public key. The private key was placed in
  # your keyring. All updates must be signed with the same key.

  manifest = (
    # This manifest is included in your app package to tell Sandstorm
    # about your app.

    appTitle = (defaultText = "Help Desk"),

    appVersion = 0,  # Increment this for every release.

    appMarketingVersion = (defaultText = "0.0.1"),
    # Human-readable representation of appVersion. Should match the way you
    # identify versions of your app in documentation and marketing.

    actions = [
      # Define your "new document" handlers here.
      ( nounPhrase = (defaultText = "workspace"),
        command = .myCommand
        # The command to run when starting for the first time. (".myCommand"
        # is just a constant defined at the bottom of the file.)
      )
    ],

    continueCommand = .myCommand,
    # This is the command called to start your app back up after it has been
    # shut down for inactivity. Here we're using the same command as for
    # starting a new instance, but you could use different commands for each
    # case.

    metadata = (
      icons = (
        appGrid = (svg = embed "helpdesk-icon.svg"),
        grain = (svg = embed "helpdesk-icon.svg"),
        market = (svg = embed "helpdesk-icon.svg"),
        marketBig = (svg = embed "helpdesk-icon.svg"),
      ),

      website = "https://github.com/ocdtrekkie/sandstorm-helpdesk",

      codeUrl = "https://github.com/ocdtrekkie/sandstorm-helpdesk",

      license = (openSource = mit),

      categories = [communications, developerTools],

      author = (
        contactEmail = "inbox@jacobweisz.com",

        pgpSignature = embed "pgp-signature",
      ),

      pgpKeyring = embed "pgp-keyring",

      #description = (defaultText = embed "path/to/description.md"),
      # The app's description in Github-flavored Markdown format, to be displayed e.g.
      # in an app store. Note that the Markdown is not permitted to contain HTML nor image tags (but
      # you can include a list of screenshots separately).

      shortDescription = (defaultText = "Support tickets"),

      screenshots = [
        (width = 1465, height = 542, jpeg = embed "screenshot1.jpg"),
      ],
      #changeLog = (defaultText = embed "path/to/sandstorm-specific/changelog.md"),
      # Documents the history of changes in Github-flavored markdown format (with the same restrictions
      # as govern `description`). We recommend formatting this with an H1 heading for each version
      # followed by a bullet list of changes.
    ),
  ),

  sourceMap = (
    # Here we defined where to look for files to copy into your package. The
    # `spk dev` command actually figures out what files your app needs
    # automatically by running it on a FUSE filesystem. So, the mappings
    # here are only to tell it where to find files that the app wants.
    searchPath = [
      ( sourcePath = "." ),  # Search this directory first.
      ( sourcePath = "/",    # Then search the system root directory.
        hidePaths = [ "home", "proc", "sys",
                      "etc/passwd", "etc/hosts", "etc/host.conf",
                      "etc/nsswitch.conf", "etc/resolv.conf" ]
        # You probably don't want the app pulling files from these places,
        # so we hide them. Note that /dev, /var, and /tmp are implicitly
        # hidden because Sandstorm itself provides them.
      )
    ]
  ),

  fileList = "sandstorm-files.list",

  alwaysInclude = [],
  # Fill this list with more names of files or directories that should be
  # included in your package, even if not listed in sandstorm-files.list.
  # Use this to force-include stuff that you know you need but which may
  # not have been detected as a dependency during `spk dev`. If you list
  # a directory here, its entire contents will be included recursively.

  bridgeConfig = (
    viewInfo = (
      # These positions are persistent API: append only; never reorder or remove.
      permissions = [
        (name = "createTickets", title = (defaultText = "Create tickets"), description = (defaultText = "Create and view own tickets, and comment on own open tickets.")),
        (name = "viewAllTickets", title = (defaultText = "View all tickets"), description = (defaultText = "Read all tickets, comments, and images.")),
        (name = "respondToTickets", title = (defaultText = "Respond to tickets"), description = (defaultText = "Comment on any open ticket.")),
        (name = "manageTickets", title = (defaultText = "Manage tickets"), description = (defaultText = "Close and reopen any ticket and update classification.")),
        (name = "manageSettings", title = (defaultText = "Manage settings"), description = (defaultText = "Configure categories, priorities, and requester reopening."))
      ],
      roles = [
        (title = (defaultText = "Requester"), permissions = [true, false, false, false, false], verbPhrase = (defaultText = "can create and discuss own tickets")),
        (title = (defaultText = "Supervisor"), permissions = [true, true, false, false, false], verbPhrase = (defaultText = "can read all tickets and discuss own tickets")),
        (title = (defaultText = "Technician"), permissions = [true, true, true, true, false], verbPhrase = (defaultText = "can respond to, close, and reopen any ticket")),
        (title = (defaultText = "Administrator"), permissions = [true, true, true, true, true], verbPhrase = (defaultText = "can manage all tickets and settings"))
      ]
    )
  )
);

const myCommand :Spk.Manifest.Command = (
  # Here we define the command used to start up your server.
  argv = ["/sandstorm-http-bridge", "8000", "--", "/bin/bash", "/opt/app/.sandstorm/launcher.sh"],
  environ = [
    # Note that this defines the *entire* environment seen by your app.
    (key = "PATH", value = "/usr/local/bin:/usr/bin:/bin"),
    (key = "SANDSTORM", value = "1"),
    # Export SANDSTORM=1 into the environment, so that apps running within Sandstorm
    # can detect if $SANDSTORM="1" at runtime, switching UI and/or backend to use
    # the app's Sandstorm-specific integration code.
  ]
);
